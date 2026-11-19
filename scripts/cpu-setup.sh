#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: sudo scripts/cpu-setup.sh [--dry-run]

Sets every CPU frequency governor to "performance", disables Intel turbo or
AMD boost, and pins scaling_min_freq = scaling_max_freq = cpuinfo_max_freq.
--dry-run prints the sysfs writes without performing them.
EOF
}

dry_run=0
for arg in "$@"; do
    case "$arg" in
        --dry-run) dry_run=1 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "unknown argument: $arg" >&2; usage >&2; exit 2 ;;
    esac
done

if (( ! dry_run )) && (( EUID != 0 )); then
    echo "run as root: sudo $0" >&2
    exit 1
fi

write_file() {
    local path=$1 value=$2
    if (( dry_run )); then
        printf 'echo %q > %q\n' "$value" "$path"
    else
        printf '%s\n' "$value" > "$path"
    fi
}

shopt -s nullglob
governors=(/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor)
if (( ${#governors[@]} == 0 )); then
    echo "no cpufreq scaling_governor files found" >&2
    exit 1
fi

available=""
if [[ -r /sys/devices/system/cpu/cpu0/cpufreq/scaling_available_governors ]]; then
    available=$(< /sys/devices/system/cpu/cpu0/cpufreq/scaling_available_governors)
fi
if [[ -n "$available" && " $available " != *" performance "* ]]; then
    echo "performance governor is not available: $available" >&2
    exit 1
fi

for governor in "${governors[@]}"; do
    write_file "$governor" performance
done

for epp in /sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference; do
    [[ -r "$epp" ]] || continue
    available_epp="${epp%/*}/energy_performance_available_preferences"
    [[ -r "$available_epp" ]] || continue
    if grep -qw performance "$available_epp"; then
        write_file "$epp" performance
    fi
done

found=0
if [[ -e /sys/devices/system/cpu/intel_pstate/no_turbo ]]; then
    write_file /sys/devices/system/cpu/intel_pstate/no_turbo 1
    found=1
fi
if [[ -e /sys/devices/system/cpu/cpufreq/boost ]]; then
    write_file /sys/devices/system/cpu/cpufreq/boost 0
    found=1
fi
if (( ! found )); then
    echo "no turbo/boost control found; cannot disable turbo" >&2
    exit 1
fi

for governor in "${governors[@]}"; do
    cpu_dir=${governor%/*}
    max_file="$cpu_dir/cpuinfo_max_freq"
    if [[ ! -r "$max_file" ]]; then
        echo "cannot read $max_file" >&2
        exit 1
    fi
    target=$(< "$max_file")
    if [[ -z "$target" || "$target" == 0 ]]; then
        echo "invalid maximum frequency in $max_file" >&2
        exit 1
    fi
    write_file "$cpu_dir/scaling_max_freq" "$target"
    write_file "$cpu_dir/scaling_min_freq" "$target"
done

if (( dry_run )); then
    echo "dry run complete"
    exit 0
fi

echo "CPU governors:"
for governor in "${governors[@]}"; do
    printf '  %s = %s\n' "$governor" "$(< "$governor")"
done
if [[ -e /sys/devices/system/cpu/intel_pstate/no_turbo ]]; then
    printf '  no_turbo = %s\n' "$(< /sys/devices/system/cpu/intel_pstate/no_turbo)"
elif [[ -e /sys/devices/system/cpu/cpufreq/boost ]]; then
    printf '  boost = %s\n' "$(< /sys/devices/system/cpu/cpufreq/boost)"
fi

max_freq_failed=0
echo "CPU frequency limits:"
for governor in "${governors[@]}"; do
    cpu_dir=${governor%/*}
    target=$(< "$cpu_dir/cpuinfo_max_freq")
    actual_min=$(< "$cpu_dir/scaling_min_freq")
    actual_max=$(< "$cpu_dir/scaling_max_freq")
    printf '  %s: min=%s max=%s target=%s\n' \
        "$cpu_dir" "$actual_min" "$actual_max" "$target"
    if [[ "$actual_min" != "$target" || "$actual_max" != "$target" ]]; then
        max_freq_failed=1
    fi
done
if (( max_freq_failed )); then
    echo "could not pin every CPU to cpuinfo_max_freq" >&2
    exit 1
fi
