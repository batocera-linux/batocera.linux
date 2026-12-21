# This file is part of The Batocera Linux Distribution (https://batocera.org).
# Copyright (c) 2026 The Batocera Team.
#
# The Batocera Linux Distribution is free software: you can redistribute it
# and/or modify it under the terms of the GNU Lesser General Public License
# as published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# The Batocera Linux Distribution is distributed in the hope that it will be
# useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Lesser
# General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with The Batocera Linux Distribution. If not, see
# <https://www.gnu.org/licenses/>.
#
# YOU MUST RETAIN THE LICENSE AND COPYRIGHT NOTICES ABOVE IN ANY
# REDISTRIBUTED VERSION OF THIS FILE.


from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, Final

from batocera_common.dataclasses import cached_dataclass

from .azahar import Azahar

if TYPE_CHECKING:
    from collections.abc import Mapping

    from batocera_launch import LibretroConfig


# the Peel-3DS launcher environment; PAN_* needs the board's Peel-3DS Mesa patches
_COMMAND_ENV: Final[Mapping[str, str]] = {
    'AZAHAR_CRO_BATCH_INVALIDATE': '1',
    'AZAHAR_GL_COPY_TILES': '1',
    'AZAHAR_GL_HOST_DEPTH': '1',
    'AZAHAR_GL_INVALIDATE_MEMO': '1',
    'AZAHAR_GL_PROGRAM_CAP': '160',
    'AZAHAR_GL_PROGRAM_MEM_MB': '170',
    'AZAHAR_GL_RENDER_THREAD': '1',
    'AZAHAR_GL_RT_LATE_PRESENT': '1',
    'AZAHAR_GL_WRITE_WAIT': '1',
    'AZAHAR_GPU_FIRST_LOOK': '2',
    'AZAHAR_GPU_FORGET_AFTER': '8',
    'AZAHAR_GPU_LOOK_EVERY': '4',
    'AZAHAR_VIDEO_CLOCK_GOVERNOR': '1',
    'AZAHAR_VS_BOOL_SPECIALIZATION': '1',
    'MESA_DISK_CACHE_DATABASE': '1',
    'mesa_glthread': 'true',
    'MESA_SHADER_CACHE_MAX_SIZE': '2G',
    'PAN_BO_CACHE_NO_LABEL': '1',
    'PAN_BO_KEEP_MAP': '1',
    'PAN_GLTHREAD_ASYNC_FENCE': '1',
    'PAN_GLTHREAD_KEEP_RANGE': '1',
    'PAN_GLTHREAD_SAFE': '1',
    'PAN_JM_OVERLAP': '1',
    'PEEL_GL_APPLY_LEAN': '1',
    'PEEL_GL_COMPOSE_NODRAIN': '1',
    'PEEL_GL_DIRECT_FS_UNIFORMS': '1',
    'PEEL_GLES_SEPARABLE_SHADERS': '0',
    'PEEL_GL_FBH_INVALIDATE_SKIP': '1',
    'PEEL_GL_FLUSH_FAST_NEG': '1',
    'PEEL_GL_FS_CONFIG_HOIST': '1',
    'PEEL_GL_GENERAL_FS': '1',
    'PEEL_GL_INDEX_ONE_PASS': '1',
    'PEEL_GL_KEEP_ATTACHMENTS': '1',
    'PEEL_GL_RENDER_PACE': 'auto',
    'PEEL_GL_RING_FENCE_SKIP': '1',
    'PEEL_GL_SHADER_AHEAD': '1',
    'PEEL_GLSL_TIDY_VS': '1',
    'PEEL_GL_SMALL_DRAWS': '6',
    'PEEL_GL_STREAM_RING': '1',
    'PEEL_GLTHREAD_BATCHES': '64',
    'PEEL_GL_VERTEX_BINDING': '1',
    'PEEL_GL_VERTEX_CACHE': '1',
    'PEEL_GL_VERTEX_CACHE_MB': '4',
    'PEEL_GL_VS_DIRECT_UNIFORMS': '1',
    'PEEL_GL_VS_STRAIGHT_JUMPS': '1',
    'PEEL_PICA_GS_FASTEMIT': '1',
    'PEEL_PICA_SW_VERTEX_MEMO': '1',
    'PEEL_PICA_VS_WORKERS': '1',
    'PEEL_WORK_RULES_DORMANT': '1',
}


@cached_dataclass
class Peel3DS(Azahar):
    # the bottom screen window of the Separate Windows layout
    has_window_rules: ClassVar[bool] = True

    @property
    def command_env(self) -> Mapping[str, str]:
        env = {**_COMMAND_ENV, 'AZAHAR_GL_ASYNC_SHADERS': self.config.get_str('3ds_shader_freeze', '2')}
        if self.config.get_bool('3ds_frameskip', True):
            env |= {'PEEL_GL_FRAMESKIP': '1', 'PEEL_FS_KEEP_FILLS': '1'}
        return env

    @property
    def disables_bezel(self) -> bool:
        # 'default' reads as unset, so the Default choice is any name the core doesn't know
        return self.config.get('3ds_screen_layout', 'top_bottom') != 'top_bottom'

    def set_core_options(self, core_options: LibretroConfig, /) -> None:
        super().set_core_options(core_options)

        core_options.set_from_config('citra_shaders_accurate_mul', '3ds_accurate_mul', default='disabled')
        core_options.set_from_config('citra_screen_upscaling', '3ds_screen_upscaling', default='off')
        core_options.set_from_config(
            'citra_screen_upscaling_sharpness', '3ds_screen_upscaling_sharpness', default='100'
        )
