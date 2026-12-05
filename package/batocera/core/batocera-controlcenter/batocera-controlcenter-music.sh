#!/bin/sh

#
# This file is part of the batocera distribution (https://batocera.org).
# Copyright (c) 2026+.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, version 3.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.
#
# YOU MUST KEEP THIS HEADER AS IT IS
#

# The music EmulationStation plays (local files or a streaming service), for the control center

ES="http://127.0.0.1:1234/music"

post() {
	curl -s --max-time 5 -X POST --data "$2" "$ES/$1" >/dev/null
}

case "$1" in
	status)
		curl -s --max-time 2 "$ES"
	;;
	get)
		# get <field> : a field of the status, empty when ES doesn't answer
		curl -s --max-time 2 "$ES" | jq -r ".$2 // empty" 2>/dev/null
	;;
	toggle|next|previous)
		post "$1"
	;;
	sources|playlists)
		# one "id<tab>name" line per entry
		curl -s --max-time 10 "$ES/$1" | jq -r '.[] | "\(.id)\t\(.name)"' 2>/dev/null
	;;
	source|playlist|skipto)
		post "$1" "$2"
	;;
	volume|ingamevolume)
		# volume|ingamevolume [0-100|+N|-N]
		if [ -z "$2" ]; then
			FIELD=volume
			test "$1" = "ingamevolume" && FIELD=ingameVolume
			curl -s --max-time 2 "$ES" | jq -r ".$FIELD // empty" 2>/dev/null
		else
			post "$1" "$2"
		fi
	;;
	ingames)
		# ingames [on|off]
		if [ -z "$2" ]; then
			curl -s --max-time 2 "$ES" | jq -r 'if .streamInGames then "true" else "" end' 2>/dev/null
		else
			test "$2" = "on" && post ingames 1 || post ingames 0
		fi
	;;
	queue)
		curl -s --max-time 5 "$ES/queue"
	;;
	*)
		echo "Usage: $0 {status|get <field>|toggle|next|previous|sources|source <id>|playlists|playlist <id>|volume|ingamevolume [value]|ingames [on|off]|queue|skipto <index>}"
		exit 1
esac
