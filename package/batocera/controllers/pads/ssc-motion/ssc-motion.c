/*
 * This file is part of The Batocera Linux Distribution (https://batocera.org).
 * Copyright (c) 2026 The Batocera Team.
 *
 * The Batocera Linux Distribution is free software: you can redistribute it
 * and/or modify it under the terms of the GNU Lesser General Public License
 * as published by the Free Software Foundation, either version 3 of the
 * License, or (at your option) any later version.
 *
 * The Batocera Linux Distribution is distributed in the hope that it will be
 * useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Lesser
 * General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public License
 * along with The Batocera Linux Distribution. If not, see
 * <https://www.gnu.org/licenses/>.
 *
 * YOU MUST RETAIN THE LICENSE AND COPYRIGHT NOTICES ABOVE IN ANY
 * REDISTRIBUTED VERSION OF THIS FILE.
 */

/*
 * Exposes the gyro and accelerometer behind a Qualcomm Snapdragon Sensor Core
 * (SSC) as the motion sensor of the built-in gamepad. The sensors only run
 * while something has the motion device open, and stop between SIGUSR1 and
 * SIGUSR2, since their samples would wake the system from suspend. SIGHUP
 * calibrates them: lying still for the gyro, then held in a few positions for
 * the accelerometer, which has to read the same gravity in all of them.
 */

#include <dirent.h>
#include <endian.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <linux/qrtr.h>
#include <linux/uinput.h>
#include <math.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/inotify.h>
#include <sys/ioctl.h>
#include <sys/signalfd.h>
#include <sys/socket.h>
#include <unistd.h>

#ifndef UI_SET_UNIQ
#define UI_SET_UNIQ _IOW(UINPUT_IOCTL_BASE, 111, char *)
#endif

#define SSC_SERVICE 400

#define QMI_REQUEST 0
#define QMI_INDICATION 4
#define QMI_HEADER_LEN 7
#define SSC_REQUEST 0x20
#define SSC_TLV_REQUEST 0x01
#define SSC_TLV_REPORT 0x02
#define SSC_TLV_JUMBO 0x10

#define MSG_DISABLE 10
#define MSG_SUID_REQUEST 512
#define MSG_SUID_EVENT 768
#define MSG_STREAM 513
#define MSG_ON_CHANGE 514
#define MSG_CAL_EVENT 1022
#define MSG_SENSOR_EVENT 1025

#define STATUS_UNRELIABLE 0

/* Where batocera-gyro follows a calibration, there once the sensors are found */
#define STEP_PATH "/var/run/ssc-motion.step"

#define SUID_LOOKUP 0xababababababababULL

#define SAMPLE_RATE 200.0f
#define TICKS_PER_10US 192
#define STANDARD_GRAVITY 9.80665f

/* A second in each position within half a minute, and how far the sensors may stray in it */
#define CALIBRATION_SAMPLES 200
#define CALIBRATION_TIMEOUT 6000
#define STILL_ACCEL 0.5f
#define STILL_GYRO 0.05f
/* The first position has to be lying down, the others may be held by hand */
#define HELD_STILL 4
#define MIN_ALIGNMENT 0.8f
#define MAX_ACCEL_BIAS 3.0f
#define MAX_FIT_ERROR 0.3f

/* The scales and ranges hid-playstation uses */
#define ACCEL_PER_G 8192
#define ACCEL_RANGE (4 * ACCEL_PER_G)
#define GYRO_PER_DEG 1024
#define GYRO_RANGE (2048 * GYRO_PER_DEG)

enum { ACCEL, GYRO, GYRO_CAL, SENSORS };

struct sensor {
	const char *type;
	uint32_t request;
	uint64_t suid[2];
	int fd;
	float value[3];
};

struct average {
	int count;
	float sum[3], min[3], max[3];
};

struct calibration {
	bool running;
	int position;
	int samples;
	struct average averages[GYRO + 1];
	float accel[5][3], gyro[3];
};

struct buffer {
	uint8_t data[256];
	size_t len;
};

struct field {
	unsigned int number;
	uint64_t value;
	const uint8_t *data;
	size_t len;
};

static struct sensor sensors[SENSORS] = {
	[ACCEL] = { .type = "accel", .request = MSG_STREAM, .fd = -1 },
	[GYRO] = { .type = "gyro", .request = MSG_STREAM, .fd = -1 },
	[GYRO_CAL] = { .type = "gyro_cal", .request = MSG_ON_CHANGE, .fd = -1 },
};

/* Which way is up in each position, the way the device is held */
static const struct {
	const char *step;
	float up[3];
} positions[] = {
	{ "flat", { 0, 0, 1 } },
	{ "upright", { 0, 1, 0 } },
	{ "left", { 1, 0, 0 } },
	{ "right", { -1, 0, 0 } },
	{ "down", { 0, 0, -1 } },
};

#define POSITIONS (int)(sizeof(positions) / sizeof(positions[0]))

static struct sockaddr_qrtr service;
static int uinput_fd;
static int gamepad_fd;
static int rotation;
static const char *bias_path;
static float accel_bias[3];
static float saved_bias[2][3];
static struct calibration calibration;

static void put(struct buffer *b, const void *data, size_t len)
{
	if (b->len + len > sizeof(b->data)) {
		fprintf(stderr, "ssc-motion: request too long\n");
		exit(1);
	}
	memcpy(b->data + b->len, data, len);
	b->len += len;
}

static void put_byte(struct buffer *b, uint8_t value)
{
	put(b, &value, 1);
}

static void put_le16(struct buffer *b, uint16_t value)
{
	value = htole16(value);
	put(b, &value, sizeof(value));
}

/* Every message here is shorter than 128 bytes, so its length is one byte */
static void put_message(struct buffer *b, unsigned int number, const struct buffer *message)
{
	put_byte(b, number << 3 | 2);
	put_byte(b, message->len);
	put(b, message->data, message->len);
}

static void put_fixed32(struct buffer *b, unsigned int number, uint32_t value)
{
	value = htole32(value);
	put_byte(b, number << 3 | 5);
	put(b, &value, sizeof(value));
}

static void put_fixed64(struct buffer *b, unsigned int number, uint64_t value)
{
	value = htole64(value);
	put_byte(b, number << 3 | 1);
	put(b, &value, sizeof(value));
}

static bool get_varint(const uint8_t **p, const uint8_t *end, uint64_t *value)
{
	*value = 0;
	for (int shift = 0; *p < end && shift < 64; shift += 7) {
		uint8_t byte = *(*p)++;

		*value |= (uint64_t)(byte & 0x7f) << shift;
		if (!(byte & 0x80))
			return true;
	}
	return false;
}

static bool get_field(const uint8_t **p, const uint8_t *end, struct field *f)
{
	uint64_t tag, len;

	if (!get_varint(p, end, &tag))
		return false;

	f->number = tag >> 3;
	switch (tag & 7) {
	case 0:
		return get_varint(p, end, &f->value);
	case 1:
		len = 8;
		break;
	case 2:
		if (!get_varint(p, end, &len))
			return false;
		break;
	case 5:
		len = 4;
		break;
	default:
		return false;
	}

	if (len > (size_t)(end - *p))
		return false;

	f->data = *p;
	f->len = len;
	f->value = 0;
	if ((tag & 7) != 2) {
		memcpy(&f->value, f->data, len);
		f->value = le64toh(f->value);
	}
	*p += len;
	return true;
}

static bool send_request(int fd, const uint64_t suid[2], uint32_t id, const struct buffer *payload)
{
	/* For the application processor, without waking it from suspend */
	static const struct buffer suspend_config = { { 0x08, 1, 0x10, 1 }, 4 };
	static uint16_t transaction;
	struct buffer request = { 0 }, message = { 0 }, address = { 0 }, packet = { 0 };

	put_message(&request, 2, payload);
	put_fixed64(&address, 1, suid[0]);
	put_fixed64(&address, 2, suid[1]);

	put_message(&message, 1, &address);
	put_fixed32(&message, 2, id);
	put_message(&message, 3, &suspend_config);
	put_message(&message, 4, &request);

	put_byte(&packet, QMI_REQUEST);
	put_le16(&packet, ++transaction);
	put_le16(&packet, SSC_REQUEST);
	put_le16(&packet, message.len + 9);
	put_byte(&packet, SSC_TLV_REQUEST);
	put_le16(&packet, message.len + 2);
	put_le16(&packet, message.len);
	put(&packet, message.data, message.len);
	put_byte(&packet, SSC_TLV_JUMBO);
	put_le16(&packet, 1);
	put_byte(&packet, 1);

	return sendto(fd, packet.data, packet.len, 0, (struct sockaddr *)&service, sizeof(service)) >= 0;
}

static void emit(int type, int code, int value)
{
	struct input_event event = { .type = type, .code = code, .value = value };

	if (write(uinput_fd, &event, sizeof(event)) < 0)
		perror("ssc-motion: uinput");
}

/*
 * The SSC reports in the panel's own orientation: x right, y up, z out of the
 * screen. Turn that to the way the device is held.
 */
static void turn_upright(const float value[3], float held[3])
{
	memcpy(held, value, 3 * sizeof(*held));
	for (int turned = 0; turned < rotation; turned += 90) {
		float previous = held[0];

		held[0] = -held[1];
		held[1] = previous;
	}
}

/* A gamepad's axes: x right, y out of its face, z towards the player */
static void emit_axes(int code, const float value[3], float scale, int range)
{
	float held[3], axes[3];

	turn_upright(value, held);
	axes[0] = held[0];
	axes[1] = held[2];
	axes[2] = -held[1];
	for (int i = 0; i < 3; i++)
		emit(EV_ABS, code + i, lrintf(fmaxf(-range, fminf(range, axes[i] * scale))));
}

static void emit_motion(uint64_t ticks)
{
	float accel[3], rate[3];

	for (int i = 0; i < 3; i++) {
		accel[i] = sensors[ACCEL].value[i] - accel_bias[i];
		rate[i] = sensors[GYRO].value[i] - sensors[GYRO_CAL].value[i];
	}

	emit_axes(ABS_X, accel, ACCEL_PER_G / STANDARD_GRAVITY, ACCEL_RANGE);
	emit_axes(ABS_RX, rate, GYRO_PER_DEG * 180 / M_PI, GYRO_RANGE);
	emit(EV_MSC, MSC_TIMESTAMP, (uint32_t)(ticks * 10 / TICKS_PER_10US));
	emit(EV_SYN, SYN_REPORT, 0);
}

/* The SSC forgets the gyro's bias at power-off, and never corrects the accelerometer */
static void load_bias(void)
{
	float *gyro = sensors[GYRO_CAL].value;
	FILE *file = fopen(bias_path, "r");

	if (!file)
		return;
	if (fscanf(file, "%f %f %f", &gyro[0], &gyro[1], &gyro[2]) != 3)
		memset(gyro, 0, sizeof(saved_bias[0]));
	if (fscanf(file, "%f %f %f", &accel_bias[0], &accel_bias[1], &accel_bias[2]) != 3)
		memset(accel_bias, 0, sizeof(accel_bias));
	memcpy(saved_bias[0], gyro, sizeof(saved_bias[0]));
	memcpy(saved_bias[1], accel_bias, sizeof(saved_bias[1]));
	fclose(file);
}

static void save_bias(void)
{
	const float *gyro = sensors[GYRO_CAL].value;
	FILE *file;

	if (!memcmp(saved_bias[0], gyro, sizeof(saved_bias[0])) &&
	    !memcmp(saved_bias[1], accel_bias, sizeof(saved_bias[1])))
		return;
	file = fopen(bias_path, "w");
	if (!file) {
		perror("ssc-motion: bias");
		return;
	}
	fprintf(file, "%f %f %f\n%f %f %f\n", gyro[0], gyro[1], gyro[2],
		accel_bias[0], accel_bias[1], accel_bias[2]);
	fclose(file);
	memcpy(saved_bias[0], gyro, sizeof(saved_bias[0]));
	memcpy(saved_bias[1], accel_bias, sizeof(saved_bias[1]));
}

static void report_step(const char *step)
{
	FILE *file = fopen(STEP_PATH, "w");

	if (!file) {
		perror("ssc-motion: " STEP_PATH);
		return;
	}
	fprintf(file, "%s\n", step);
	fclose(file);
}

/* Not every gamepad has motors */
static void rumble(void)
{
	static struct ff_effect effect = {
		.type = FF_RUMBLE,
		.id = -1,
		.u.rumble = { .strong_magnitude = 0xffff, .weak_magnitude = 0xffff },
		.replay.length = 1000,
	};
	struct input_event event = { .type = EV_FF, .value = 1 };

	/* Some drivers time an effect from its upload */
	if (ioctl(gamepad_fd, EVIOCSFF, &effect) < 0)
		return;
	event.code = effect.id;
	if (write(gamepad_fd, &event, sizeof(event)) < 0)
		perror("ssc-motion: rumble");
}

static float distance(const float a[3], const float b[3])
{
	return sqrtf((a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1]) + (a[2] - b[2]) * (a[2] - b[2]));
}

/*
 * Whichever way the device faces, gravity is as strong. So the readings lie on
 * a sphere, and its centre is the accelerometer's bias.
 */
static bool fit_accel_bias(float bias[3])
{
	static const float zero[3];
	float gravity = 0;

	memset(bias, 0, 3 * sizeof(*bias));
	for (int round = 0; round < 1000; round++) {
		float centre[3] = { 0 };

		gravity = 0;
		for (int i = 0; i < POSITIONS; i++)
			gravity += distance(calibration.accel[i], bias) / POSITIONS;
		for (int i = 0; i < POSITIONS; i++) {
			const float *accel = calibration.accel[i];
			float length = distance(accel, bias);

			for (int j = 0; j < 3; j++)
				centre[j] += (accel[j] - gravity * (accel[j] - bias[j]) / length) / POSITIONS;
		}
		memcpy(bias, centre, sizeof(centre));
	}

	for (int i = 0; i < POSITIONS; i++)
		if (fabsf(distance(calibration.accel[i], bias) - gravity) > MAX_FIT_ERROR)
			return false;
	return distance(bias, zero) < MAX_ACCEL_BIAS;
}

static void finish_position(void)
{
	const struct average *averages = calibration.averages;
	float bias[3];

	for (int i = 0; i < 3; i++) {
		calibration.accel[calibration.position][i] = averages[ACCEL].sum[i] / averages[ACCEL].count;
		if (calibration.position == 0)
			calibration.gyro[i] = averages[GYRO].sum[i] / averages[GYRO].count;
	}
	calibration.samples = 0;
	if (++calibration.position < POSITIONS) {
		rumble();
		report_step(positions[calibration.position].step);
		return;
	}

	calibration.running = false;
	if (!fit_accel_bias(bias)) {
		report_step("failed");
		return;
	}
	memcpy(accel_bias, bias, sizeof(accel_bias));
	memcpy(sensors[GYRO_CAL].value, calibration.gyro, sizeof(calibration.gyro));
	save_bias();
	rumble();
	report_step("done");
}

static void calibrate(int sensor)
{
	struct average *averages = calibration.averages, *average = &averages[sensor];
	const float *value = sensors[sensor].value;
	float still = sensor == ACCEL ? STILL_ACCEL : STILL_GYRO;
	bool steady = true;

	if (sensor == GYRO && ++calibration.samples > CALIBRATION_TIMEOUT) {
		calibration.running = false;
		report_step("failed");
		return;
	}

	if (calibration.position > 0)
		still *= HELD_STILL;
	for (int i = 0; i < 3; i++) {
		average->sum[i] += value[i];
		average->min[i] = average->count ? fminf(average->min[i], value[i]) : value[i];
		average->max[i] = average->count ? fmaxf(average->max[i], value[i]) : value[i];
		steady &= average->max[i] - average->min[i] <= still;
	}
	average->count++;

	if (sensor == ACCEL) {
		const float *up = positions[calibration.position].up;
		float held[3];

		turn_upright(value, held);
		steady &= held[0] * up[0] + held[1] * up[1] + held[2] * up[2] > MIN_ALIGNMENT * STANDARD_GRAVITY;
	}
	if (steady && (averages[ACCEL].count < CALIBRATION_SAMPLES || averages[GYRO].count < CALIBRATION_SAMPLES))
		return;
	if (steady)
		finish_position();
	memset(averages, 0, sizeof(calibration.averages));
}

static void handle_event(struct sensor *sensor, const uint8_t *p, size_t len)
{
	const uint8_t *end = p + len;
	const uint8_t *payload = NULL;
	size_t payload_len = 0;
	uint64_t ticks = 0;
	uint32_t id = 0;
	struct field f;

	while (get_field(&p, end, &f)) {
		if (f.number == 1) {
			id = f.value;
		} else if (f.number == 2) {
			ticks = f.value;
		} else if (f.number == 3) {
			payload = f.data;
			payload_len = f.len;
		}
	}
	if (!payload)
		return;

	p = payload;
	end = payload + payload_len;
	if (id == MSG_SENSOR_EVENT) {
		const uint8_t *status = payload;

		while (get_field(&status, end, &f))
			if (f.number == 2 && f.value == STATUS_UNRELIABLE)
				return;
	}
	while (get_field(&p, end, &f)) {
		if (id == MSG_SUID_EVENT && f.number == 2) {
			const uint8_t *suid = f.data;
			struct field half;

			while (get_field(&suid, f.data + f.len, &half))
				if (half.number == 1 || half.number == 2)
					sensor->suid[half.number - 1] = half.value;
			return;
		}
		if (f.number == 1 && f.len >= sizeof(sensor->value) &&
		    id == (sensor == &sensors[GYRO_CAL] ? MSG_CAL_EVENT : MSG_SENSOR_EVENT)) {
			memcpy(sensor->value, f.data, sizeof(sensor->value));
			if (calibration.running && sensor != &sensors[GYRO_CAL])
				calibrate(sensor - sensors);
			if (sensor == &sensors[GYRO])
				emit_motion(ticks);
			return;
		}
	}
}

static void handle_packet(struct sensor *sensor)
{
	uint8_t packet[4096];
	ssize_t len = recv(sensor->fd, packet, sizeof(packet), MSG_DONTWAIT);
	const uint8_t *p = packet + QMI_HEADER_LEN, *end = packet + len;

	if (len < QMI_HEADER_LEN || packet[0] != QMI_INDICATION)
		return;

	while (end - p >= 3) {
		uint8_t type = p[0];
		size_t tlv_len = p[1] | p[2] << 8;

		p += 3;
		if (tlv_len > (size_t)(end - p))
			return;
		/* The report is an array with its own 16-bit length */
		if (type == SSC_TLV_REPORT && tlv_len >= 2) {
			const uint8_t *report = p + 2;
			struct field f;

			while (get_field(&report, p + tlv_len, &f))
				if (f.number == 2 && f.data)
					handle_event(sensor, f.data, f.len);
		}
		p += tlv_len;
	}
}

static int open_qrtr(void)
{
	int fd = socket(AF_QIPCRTR, SOCK_DGRAM | SOCK_CLOEXEC, 0);

	if (fd < 0) {
		perror("ssc-motion: qrtr");
		exit(1);
	}
	return fd;
}

static void start_lookup(struct sensor *sensor)
{
	static const uint64_t lookup[2] = { SUID_LOOKUP, SUID_LOOKUP };
	struct buffer payload = { 0 }, type = { 0 };

	put(&type, sensor->type, strlen(sensor->type));
	put_message(&payload, 1, &type);
	/* Ask to be told when the sensor registers later */
	put_byte(&payload, 2 << 3);
	put_byte(&payload, 1);

	sensor->fd = open_qrtr();
	send_request(sensor->fd, lookup, MSG_SUID_REQUEST, &payload);
}

static void stop_sensor(struct sensor *sensor)
{
	static const struct buffer empty;

	if (sensor->fd < 0)
		return;
	if (sensor->suid[0] || sensor->suid[1])
		send_request(sensor->fd, sensor->suid, MSG_DISABLE, &empty);
	close(sensor->fd);
	sensor->fd = -1;
}

static void start_sensor(struct sensor *sensor)
{
	struct buffer payload = { 0 };
	float rate = SAMPLE_RATE;
	uint32_t bits;

	if (sensor->request == MSG_STREAM) {
		memcpy(&bits, &rate, sizeof(bits));
		put_fixed32(&payload, 1, bits);
	}
	sensor->fd = open_qrtr();
	send_request(sensor->fd, sensor->suid, sensor->request, &payload);
}

static bool sensors_found(void)
{
	for (int i = 0; i < SENSORS; i++)
		if (!sensors[i].suid[0] && !sensors[i].suid[1])
			return false;
	return true;
}

static int open_gamepad(const char *phys, char *name, char *uniq, size_t size)
{
	struct dirent *entry;
	int gamepad = -1;
	DIR *dir = opendir("/dev/input");

	while (dir && gamepad < 0 && (entry = readdir(dir))) {
		char value[256] = "";
		int fd;

		if (strncmp(entry->d_name, "event", 5))
			continue;
		fd = openat(dirfd(dir), entry->d_name, O_RDWR | O_CLOEXEC);
		if (fd < 0)
			continue;
		if (ioctl(fd, EVIOCGPHYS(sizeof(value) - 1), value) >= 0 && !strcmp(value, phys) &&
		    ioctl(fd, EVIOCGNAME(size - 1), name) >= 0 &&
		    ioctl(fd, EVIOCGUNIQ(size - 1), uniq) >= 0)
			gamepad = fd;
		else
			close(fd);
	}
	if (dir)
		closedir(dir);
	return gamepad;
}

static void setup_axis(int code, int range, int resolution)
{
	struct uinput_abs_setup setup = {
		.code = code,
		.absinfo = { .minimum = -range, .maximum = range, .resolution = resolution },
	};

	if (ioctl(uinput_fd, UI_ABS_SETUP, &setup) < 0) {
		perror("ssc-motion: UI_ABS_SETUP");
		exit(1);
	}
}

/* Creates the motion device and returns an inotify fd that reports its users */
static int create_device(const char *gamepad, const char *uniq)
{
	struct uinput_setup setup = { .id = { .bustype = BUS_VIRTUAL } };
	char sysname[64], path[PATH_MAX];
	struct dirent *entry;
	int watch = -1;
	DIR *dir;

	snprintf(setup.name, sizeof(setup.name), "%.60s Motion Sensors", gamepad);

	uinput_fd = open("/dev/uinput", O_WRONLY | O_CLOEXEC);
	if (uinput_fd < 0 ||
	    ioctl(uinput_fd, UI_SET_PROPBIT, INPUT_PROP_ACCELEROMETER) < 0 ||
	    ioctl(uinput_fd, UI_SET_EVBIT, EV_ABS) < 0 ||
	    ioctl(uinput_fd, UI_SET_EVBIT, EV_MSC) < 0 ||
	    ioctl(uinput_fd, UI_SET_MSCBIT, MSC_TIMESTAMP) < 0 ||
	    ioctl(uinput_fd, UI_SET_UNIQ, uniq) < 0 ||
	    ioctl(uinput_fd, UI_DEV_SETUP, &setup) < 0) {
		perror("ssc-motion: uinput");
		exit(1);
	}
	for (int i = 0; i < 3; i++) {
		setup_axis(ABS_X + i, ACCEL_RANGE, ACCEL_PER_G);
		setup_axis(ABS_RX + i, GYRO_RANGE, GYRO_PER_DEG);
	}
	if (ioctl(uinput_fd, UI_DEV_CREATE) < 0 ||
	    ioctl(uinput_fd, UI_GET_SYSNAME(sizeof(sysname)), sysname) < 0) {
		perror("ssc-motion: UI_DEV_CREATE");
		exit(1);
	}

	snprintf(path, sizeof(path), "/sys/devices/virtual/input/%s", sysname);
	dir = opendir(path);
	while (dir && watch < 0 && (entry = readdir(dir))) {
		if (strncmp(entry->d_name, "event", 5))
			continue;
		snprintf(path, sizeof(path), "/dev/input/%s", entry->d_name);
		watch = inotify_init1(IN_CLOEXEC | IN_NONBLOCK);
		if (inotify_add_watch(watch, path, IN_OPEN | IN_CLOSE) < 0) {
			perror("ssc-motion: inotify");
			exit(1);
		}
	}
	if (dir)
		closedir(dir);
	if (watch < 0) {
		fprintf(stderr, "ssc-motion: no event node for %s\n", sysname);
		exit(1);
	}
	return watch;
}

static int count_users(int watch, int users)
{
	char events[4096] __attribute__((aligned(__alignof__(struct inotify_event))));
	ssize_t len;

	while ((len = read(watch, events, sizeof(events))) > 0) {
		for (char *p = events; p < events + len;) {
			struct inotify_event *event = (struct inotify_event *)p;

			if (event->mask & IN_OPEN)
				users++;
			else if (event->mask & IN_CLOSE && users > 0)
				users--;
			p += sizeof(*event) + event->len;
		}
	}
	return users;
}

int main(int argc, char *argv[])
{
	struct sockaddr_qrtr control;
	struct qrtr_ctrl_pkt packet = {
		.cmd = htole32(QRTR_TYPE_NEW_LOOKUP),
		.server.service = htole32(SSC_SERVICE),
	};
	socklen_t control_len = sizeof(control);
	char name[128] = "", uniq[128] = "";
	bool streaming = false, suspended = false;
	int lookup_fd, signal_fd, watch = -1, users = 0;
	sigset_t signals;

	if (argc < 4) {
		fprintf(stderr, "Usage: %s <0|90|180|270> <bias file> <gamepad phys>...\n", argv[0]);
		return 1;
	}
	rotation = atoi(argv[1]);
	bias_path = argv[2];
	load_bias();
	unlink(STEP_PATH);

	gamepad_fd = -1;
	for (int i = 3; i < argc && gamepad_fd < 0; i++)
		gamepad_fd = open_gamepad(argv[i], name, uniq, sizeof(name));
	if (gamepad_fd < 0) {
		fprintf(stderr, "ssc-motion: no built-in gamepad with a uniq\n");
		return 1;
	}

	sigemptyset(&signals);
	sigaddset(&signals, SIGHUP);
	sigaddset(&signals, SIGUSR1);
	sigaddset(&signals, SIGUSR2);
	sigprocmask(SIG_BLOCK, &signals, NULL);
	signal_fd = signalfd(-1, &signals, SFD_CLOEXEC);
	if (signal_fd < 0) {
		perror("ssc-motion: signalfd");
		return 1;
	}

	/* The name service keeps reporting the SSC as the DSP starts and stops */
	lookup_fd = open_qrtr();
	if (getsockname(lookup_fd, (struct sockaddr *)&control, &control_len) < 0) {
		perror("ssc-motion: getsockname");
		return 1;
	}
	control.sq_port = QRTR_PORT_CTRL;
	if (sendto(lookup_fd, &packet, sizeof(packet), 0, (struct sockaddr *)&control, sizeof(control)) < 0) {
		perror("ssc-motion: lookup");
		return 1;
	}

	for (;;) {
		struct pollfd fds[SENSORS + 3] = {
			[SENSORS] = { .fd = lookup_fd, .events = POLLIN },
			[SENSORS + 1] = { .fd = watch, .events = POLLIN },
			[SENSORS + 2] = { .fd = signal_fd, .events = POLLIN },
		};
		struct signalfd_siginfo info;

		for (int i = 0; i < SENSORS; i++)
			fds[i] = (struct pollfd){ .fd = sensors[i].fd, .events = POLLIN };

		if (poll(fds, SENSORS + 3, -1) < 0) {
			if (errno == EINTR)
				continue;
			perror("ssc-motion: poll");
			return 1;
		}

		for (int i = 0; i < SENSORS; i++) {
			if (!fds[i].revents)
				continue;
			handle_packet(&sensors[i]);
			if (!streaming && (sensors[i].suid[0] || sensors[i].suid[1])) {
				close(sensors[i].fd);
				sensors[i].fd = -1;
			}
		}

		if (fds[SENSORS].revents &&
		    recv(lookup_fd, &packet, sizeof(packet), 0) == sizeof(packet) && packet.server.service) {
			for (int i = 0; i < SENSORS; i++) {
				if (sensors[i].fd >= 0)
					close(sensors[i].fd);
				sensors[i].fd = -1;
				memset(sensors[i].suid, 0, sizeof(sensors[i].suid));
			}
			streaming = false;
			if (le32toh(packet.cmd) == QRTR_TYPE_NEW_SERVER) {
				service.sq_family = AF_QIPCRTR;
				service.sq_node = le32toh(packet.server.node);
				service.sq_port = le32toh(packet.server.port);
				for (int i = 0; i < SENSORS; i++)
					start_lookup(&sensors[i]);
			}
		}

		if (fds[SENSORS + 2].revents && read(signal_fd, &info, sizeof(info)) == sizeof(info)) {
			if (info.ssi_signo == SIGHUP) {
				calibration = (struct calibration){ .running = true };
				report_step(positions[0].step);
			} else {
				suspended = info.ssi_signo == SIGUSR1;
			}
		}

		if (watch < 0 && sensors_found()) {
			watch = create_device(name, uniq);
			report_step("ready");
		}
		if (watch >= 0)
			users = count_users(watch, users);

		if (streaming != ((users > 0 || calibration.running) && !suspended) && sensors_found()) {
			streaming = !streaming;
			for (int i = 0; i < SENSORS; i++) {
				if (streaming)
					start_sensor(&sensors[i]);
				else
					stop_sensor(&sensors[i]);
			}
			if (!streaming)
				save_bias();
		}
	}
}
