#
# This file is part of Glances.
#
# Copyright (C) 2020 Kirby Banman <kirby.banman@gmail.com>
# Copyright (C) 2024 Nicolas Hennion <nicolashennion@gmail.com>
#
# SPDX-License-Identifier: LGPL-3.0-only
#

"""GPU plugin for Glances.

Currently supported:
- NVIDIA GPU (need pynvml lib)
- AMD GPU (no lib needed)
- Intel GPU (no lib needed)
- ARM GPU (Linux kernel >= 6.0, no lib needed; drivers: msm/Adreno,
  Panfrost, Panthor, v3d, Lima, Etnaviv)

Quick test:
- Start Glances
- In a terminal: vblank_mode=0 glxgears
"""

import glances.gpu_percent as gpu_avg_stats
from glances.globals import to_fahrenheit
from glances.logger import logger
from glances.plugins.gpu.cards.amd import AmdGPU
from glances.plugins.gpu.cards.arm import ArmGPU
from glances.plugins.gpu.cards.intel import IntelGPU
from glances.plugins.gpu.cards.nvidia import NvidiaGPU
from glances.plugins.plugin.model import GlancesPluginModel

# Fields description
# description: human readable description
# short_name: shortname to use un UI
# unit: unit type
# rate: is it a rate ? If yes, // by time_since_update when displayed,
# min_symbol: Auto unit should be used if value > than 1 'X' (K, M, G)...
fields_description = {
    'gpu_id': {
        'description': 'GPU identification',
    },
    'name': {
        'description': 'GPU name',
    },
    'mem': {
        'description': 'Memory consumption',
        'unit': 'percent',
    },
    'proc': {
        'description': 'GPU processor consumption',
        'unit': 'percent',
    },
    'temperature': {
        'description': 'GPU temperature',
        'unit': 'celsius',
    },
    'fan_speed': {
        'description': 'GPU fan speed',
        'unit': 'percent',
    },
    'power': {
        'description': 'GPU power draw',
        'unit': 'watt',
    },
    'gpu_clock': {
        'description': 'GPU core clock speed',
        'unit': 'megahertz',
    },
    'mem_clock': {
        'description': 'GPU memory clock speed',
        'unit': 'megahertz',
    },
}

# Define the history items list
# All items in this list will be historised if the --enable-history tag is set
items_history_list = [
    {'name': 'proc', 'description': 'GPU processor', 'y_unit': '%'},
    {'name': 'mem', 'description': 'Memory consumption', 'y_unit': '%'},
]


class GpuPlugin(GlancesPluginModel):
    """Glances GPU plugin.

    stats is a list of dictionaries with one entry per GPU
    """

    def __init__(self, args=None, config=None):
        """Init the plugin."""
        super().__init__(
            args=args,
            config=config,
            items_history_list=items_history_list,
            stats_init_value=[],
            fields_description=fields_description,
        )
        # Init the Nvidia GPU API
        try:
            self.nvidia = NvidiaGPU()
        except Exception as e:
            logger.debug(f'Nvidia GPU initialization error: {e}')
            self.nvidia = None

        # Init the AMD GPU API
        try:
            self.amd = AmdGPU()
        except Exception as e:
            logger.debug(f'AMD GPU initialization error: {e}')
            self.amd = None
        # Just for test purpose (uncomment to test on computer without AMD GPU)
        # self.amd = AmdGPU(drm_root_folder='./tests-data/plugins/gpu/amd/sys/class/drm')

        # Init the Intel GPU API
        try:
            self.intel = IntelGPU()
        except Exception as e:
            logger.debug(f'Intel GPU initialization error: {e}')
            self.intel = None
        # Just for test purpose (uncomment to test on computer without Intel GPU)
        # self.intel = IntelGPU(drm_root_folder='./tests-data/plugins/gpu/intel/sys/class/drm')

        # Init the ARM GPU API (msm, panfrost, panthor, v3d, lima, etnaviv)
        try:
            self.arm = ArmGPU()
        except Exception as e:
            logger.debug(f'ARM GPU initialization error: {e}')
            self.arm = None
        # Just for test purpose (uncomment to test on computer without ARM GPU)
        # self.arm = ArmGPU(
        #     drm_root_folder='./tests-data/plugins/gpu/arm/sys/class/drm',
        #     proc_root_folder='./tests-data/plugins/gpu/arm/proc',
        # )

        # We want to display the stat in the curse interface
        self.display_curse = True

    def exit(self):
        """Overwrite the exit method to close the GPU API."""
        # Each backend may be None if its initialization failed.
        if self.nvidia:
            self.nvidia.exit()
        if self.amd:
            self.amd.exit()
        if self.intel:
            self.intel.exit()
        if self.arm:
            self.arm.exit()
        # Call the father exit method
        super().exit()

    def get_key(self):
        """Return the key of the list."""
        return 'gpu_id'

    @GlancesPluginModel._check_decorator
    @GlancesPluginModel._log_result_decorator
    def update(self):
        """Update the GPU stats."""
        # Init new stats
        stats = self.get_init_value()

        # Get the stats
        if self.nvidia:
            stats.extend(self.nvidia.get_device_stats())
        if self.amd:
            stats.extend(self.amd.get_device_stats())
        if self.intel:
            stats.extend(self.intel.get_device_stats())
        if self.arm:
            stats.extend(self.arm.get_device_stats())

        # !!!
        # Uncomment to test on computer without Nvidia GPU
        # One GPU sample:
        # stats = [
        #     {
        #         "key": "gpu_id",
        #         "gpu_id": "nvidia0",
        #         "name": "Fake GeForce GTX",
        #         "mem": 5.792331695556641,
        #         "proc": 4,
        #         "temperature": 26,
        #         "fan_speed": 30,
        #     }
        # ]
        # Two GPU sample:
        # stats = [
        #     {
        #         "key": "gpu_id",
        #         "gpu_id": "nvidia0",
        #         "name": "Fake GeForce GTX1",
        #         "mem": 5.792331695556641,
        #         "proc": 4,
        #         "temperature": 26,
        #         "fan_speed": 30,
        #     },
        #     {
        #         "key": "gpu_id",
        #         "gpu_id": "nvidia1",
        #         "name": "Fake GeForce GTX1",
        #         "mem": 15,
        #         "proc": 8,
        #         "temperature": 65,
        #         "fan_speed": 75,
        #     },
        # ]
        if gpu_avg_stats.get_gpu_mem:
            avg_mem = self._get_mean("mem")
            if avg_mem is None:
                avg_mem = 0
            gpu_avg_stats.gpu_mem = avg_mem

        if gpu_avg_stats.get_gpu_proc:
            avg_proc = self._get_mean("proc")
            if avg_proc is None:
                avg_proc = 0
            gpu_avg_stats.gpu_proc = avg_proc

        # Update the stats
        self.stats = stats

        return self.stats

    def update_views(self):
        """Update stats views."""
        # Call the father's method
        super().update_views()

        # Add specifics information
        # Alert
        for i in self.stats:
            # Init the views for the current GPU
            self.views[i[self.get_key()]] = {
                'proc': {},
                'mem': {},
                'temperature': {},
                'fan_speed': {},
                'power': {},
            }
            # Processor alert
            if i.get('proc') is not None:
                alert = self.get_alert(i['proc'], header='proc')
                self.views[i[self.get_key()]]['proc']['decoration'] = alert
            # Memory alert
            if i.get('mem') is not None:
                alert = self.get_alert(i['mem'], header='mem')
                self.views[i[self.get_key()]]['mem']['decoration'] = alert
            # Temperature alert
            if i.get('temperature') is not None:
                alert = self.get_alert(i['temperature'], header='temperature')
                self.views[i[self.get_key()]]['temperature']['decoration'] = alert
            # Fan speed alert
            if i.get('fan_speed') is not None:
                alert = self.get_alert(i['fan_speed'], header='fan_speed')
                self.views[i[self.get_key()]]['fan_speed']['decoration'] = alert
            # Power alert
            if i.get('power') is not None:
                alert = self.get_alert(i['power'], header='power')
                self.views[i[self.get_key()]]['power']['decoration'] = alert

        return True

    def _has_field(self, key):
        """Return True if at least one GPU has a non-None value for the given key."""
        return any(s.get(key) is not None for s in self.stats if s is not None)

    def _get_mean(self, key):
        """Calculate mean value for a given key across all GPU stats.

        Returns None if calculation fails (e.g., missing data).
        """
        try:
            values = [s[key] for s in self.stats if s is not None and s.get(key) is not None]
            if not values:
                return None
            return sum(values) / len(values)
        except (TypeError, ZeroDivisionError):
            return None

    def _format_value(self, value, unit='%'):
        """Format a value with unit, or return N/A if value is None."""
        if value is None:
            return '{:>4}'.format('N/A')
        return f'{value:>3.0f}{unit}'

    def _build_header(self):
        """Build the header string based on GPU count and names."""
        same_name = all(s['name'] == self.stats[0]['name'] for s in self.stats)
        gpu_name = self.stats[0]['name']
        gpu_count = len(self.stats)

        if gpu_count > 1:
            if same_name:
                header = f'{gpu_count} {gpu_name}'
            else:
                header = f'{gpu_count} GPUs'
        elif same_name:
            header = gpu_name
        else:
            header = 'GPU'
        return header[:17]

    def _add_metric_line(self, ret, key, label, label_mean, unit='%'):
        """Add a metric line (label + value) to the curse output.

        Args:
            ret: The return list to append to
            key: The metric key (e.g., 'proc', 'mem', 'temperature')
            label: Label for single GPU mode
            label_mean: Label for multi-GPU mean mode
            unit: Unit suffix for the value (default: '%')
        """
        gpu_stats = self.stats[0]
        is_multi = len(self.stats) > 1

        ret.append(self.curse_new_line())
        ret.append(self.curse_add_line(f'{label_mean if is_multi else label:13}'))
        mean_value = self._get_mean(key)
        ret.append(
            self.curse_add_line(
                self._format_value(mean_value, unit),
                self.get_views(item=gpu_stats[self.get_key()], key=key, option='decoration'),
            )
        )

    def _msg_curse_summary(self, ret, args):
        """Build curse output for summary view (single GPU or mean mode)."""
        self._add_metric_line(ret, 'proc', 'proc:', 'proc mean:')
        self._add_metric_line(ret, 'mem', 'mem:', 'mem mean:')

        # Temperature needs special handling for Fahrenheit conversion
        gpu_stats = self.stats[0]
        is_multi = len(self.stats) > 1
        ret.append(self.curse_new_line())
        ret.append(self.curse_add_line('{:13}'.format('temp mean:' if is_multi else 'temperature:')))
        mean_temp = self._get_mean('temperature')
        if mean_temp is not None and args and args.fahrenheit:
            mean_temp = to_fahrenheit(mean_temp)
        unit = 'F' if args and args.fahrenheit else 'C'
        ret.append(
            self.curse_add_line(
                self._format_value(mean_temp, unit),
                self.get_views(item=gpu_stats[self.get_key()], key='temperature', option='decoration'),
            )
        )

        # Fan speed (with alert color)
        if self._has_field('fan_speed'):
            ret.append(self.curse_new_line())
            ret.append(self.curse_add_line('{:13}'.format('fan mean:' if is_multi else 'fan:')))
            mean_fan = self._get_mean('fan_speed')
            ret.append(
                self.curse_add_line(
                    self._format_value(mean_fan),
                    self.get_views(item=gpu_stats[self.get_key()], key='fan_speed', option='decoration'),
                )
            )

        # Power draw (with alert color)
        if self._has_field('power'):
            ret.append(self.curse_new_line())
            ret.append(self.curse_add_line('{:13}'.format('power mean:' if is_multi else 'power:')))
            mean_power = self._get_mean('power')
            ret.append(
                self.curse_add_line(
                    self._format_value(mean_power, 'W'),
                    self.get_views(item=gpu_stats[self.get_key()], key='power', option='decoration'),
                )
            )

        # Clock speeds
        if self._has_field('gpu_clock'):
            ret.append(self.curse_new_line())
            gpu_clock = self._get_mean('gpu_clock')
            mem_clock = self._get_mean('mem_clock')
            ret.append(self.curse_add_line('{:13}'.format('clk gpu/mem:')))
            clk_str = '{:>4}/{:>4}'.format(
                f'{gpu_clock:.0f}' if gpu_clock is not None else 'N/A',
                f'{mem_clock:.0f}' if mem_clock is not None else 'N/A',
            )
            ret.append(self.curse_add_line(clk_str))

    def _msg_curse_multi(self, ret):
        """Build curse output for multi-GPU detailed view."""
        for gpu_stats in self.stats:
            ret.append(self.curse_new_line())
            # id_msg = '{:7}'.format(gpu_stats['gpu_id'])
            id_msg = '{:7}'.format(gpu_stats['name'][0:9])
            msg = f'{id_msg}'
            ret.append(self.curse_add_line(msg))
            if gpu_stats.get('proc') is not None:
                proc_msg = self._format_value(gpu_stats.get('proc'))
                msg = f' {proc_msg}'
                ret.append(
                    self.curse_add_line(
                        msg,
                        self.get_views(item=gpu_stats[self.get_key()], key='proc', option='decoration'),
                    )
                )
            if gpu_stats.get('mem') is not None:
                mem_msg = self._format_value(gpu_stats.get('mem'))
                msg += f' mem {mem_msg}'
                ret.append(
                    self.curse_add_line(
                        msg,
                        self.get_views(item=gpu_stats[self.get_key()], key='mem', option='decoration'),
                    )
                )

    def msg_curse(self, args=None, max_width=None):
        """Return the dict to display in the curse interface."""
        ret = []

        # Only process if stats exist, not empty (issue #871) and plugin not disabled
        if not self.stats or self.is_disabled():
            return ret

        # Header
        ret.append(self.curse_add_line(self._build_header(), "TITLE"))

        # Build the string message
        if len(self.stats) == 1 or args.meangpu:
            self._msg_curse_summary(ret, args)
        else:
            self._msg_curse_multi(ret)

        return ret
