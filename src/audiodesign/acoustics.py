"""Formulas de acustica y audio profesional (sin dependencias externas)."""

from __future__ import annotations

import math

COPPER_RESISTIVITY = 0.0172  # ohm * mm2 / m a 20 C


def speed_of_sound(temp_c: float = 20.0) -> float:
    return 331.3 + 0.606 * temp_c


def delay_ms(distance_m: float, temp_c: float = 20.0) -> float:
    return distance_m / speed_of_sound(temp_c) * 1000.0


def tower_delay_ms(distance_from_main_m: float, temp_c: float = 20.0, haas_ms: float = 10.0) -> float:
    """Retardo de una torre/fill: tiempo de viaje del sonido principal + offset Haas."""
    return delay_ms(distance_from_main_m, temp_c) + haas_ms


def db_power(ratio: float) -> float:
    return 10.0 * math.log10(ratio)


def db_voltage(ratio: float) -> float:
    return 20.0 * math.log10(ratio)


def spl_at_distance(sensitivity_db: float, power_w: float, distance_m: float, n_cabinets: int = 1) -> float:
    """SPL continuo a campo libre. n_cabinets suma incoherente (+10log N), conservador."""
    if power_w <= 0 or distance_m <= 0 or n_cabinets <= 0:
        raise ValueError("power_w, distance_m y n_cabinets deben ser > 0")
    return sensitivity_db + db_power(power_w) + db_power(n_cabinets) - db_voltage(distance_m)


def attenuation_between(distance_near_m: float, distance_far_m: float) -> float:
    """Perdida en dB entre dos distancias (ley inversa del cuadrado)."""
    return db_voltage(distance_far_m / distance_near_m)


def required_power_w(target_spl_db: float, sensitivity_db: float, distance_m: float,
                     headroom_db: float = 0.0, n_cabinets: int = 1) -> float:
    """Potencia electrica (W) para alcanzar target_spl + headroom a distance_m."""
    needed_db = target_spl_db + headroom_db - sensitivity_db + db_voltage(distance_m) - db_power(n_cabinets)
    return 10.0 ** (needed_db / 10.0)


def amp_power_range_w(speaker_rms_w: float) -> tuple[float, float]:
    """Regla practica: amplificador entre 1x y 2x la potencia continua (programa) del altavoz."""
    return speaker_rms_w, speaker_rms_w * 2.0


def series_ohm(*loads: float) -> float:
    return sum(loads)


def parallel_ohm(*loads: float) -> float:
    return 1.0 / sum(1.0 / z for z in loads)


def cable_loss_db(length_m: float, section_mm2: float, load_ohm: float) -> float:
    """Perdida de potencia en cable de altavoz (ida y vuelta, cobre)."""
    r_cable = COPPER_RESISTIVITY * 2.0 * length_m / section_mm2
    return -db_voltage(load_ohm / (load_ohm + r_cable))


def damping_factor(load_ohm: float, length_m: float, section_mm2: float) -> float:
    r_cable = COPPER_RESISTIVITY * 2.0 * length_m / section_mm2
    return load_ohm / r_cable if r_cable else float("inf")


def sub_endfire_delay_ms(spacing_m: float, temp_c: float = 20.0) -> float:
    """Retardo entre subs en arreglo end-fire (separacion tipica ~ 1/4 de longitud de onda)."""
    return delay_ms(spacing_m, temp_c)


def quarter_wave_spacing_m(freq_hz: float, temp_c: float = 20.0) -> float:
    return speed_of_sound(temp_c) / freq_hz / 4.0


def sub_to_main_delay_ms(horizontal_m: float, vertical_m: float, temp_c: float = 20.0) -> float:
    return delay_ms(math.hypot(horizontal_m, vertical_m), temp_c)


def pag_db(d0: float, d1: float, d2: float, d4: float, nom: int = 1, fsm_db: float = 6.0) -> float:
    """Potential Acoustic Gain: D0 orador-oyente lejano, D1 mic-altavoz, D2 oyente-altavoz, D4 orador-mic."""
    return db_voltage((d0 * d1) / (d2 * d4)) - db_power(max(nom, 1)) - fsm_db


def nag_db(d0: float, d3: float) -> float:
    """Needed Acoustic Gain: D0 orador-oyente lejano, D3 orador-oyente cercano."""
    return db_voltage(d0 / d3)


def nom_penalty_db(nom: int) -> float:
    return db_power(max(nom, 1))


def rt60_sabine(volume_m3: float, absorption_m2: float) -> float:
    return 0.161 * volume_m3 / absorption_m2


def absorption_needed_m2(volume_m3: float, target_rt60_s: float) -> float:
    return 0.161 * volume_m3 / target_rt60_s


def critical_distance_m(volume_m3: float, rt60_s: float, q: float = 5.0) -> float:
    """Distancia critica: Dc = 0.057 * sqrt(Q * V / RT60)."""
    return 0.057 * math.sqrt(q * volume_m3 / rt60_s)


def line_total_load_w(taps: list[tuple[int, float]]) -> float:
    """taps = [(cantidad, vatios_por_altavoz), ...]"""
    return sum(n * w for n, w in taps)


def line_amp_size_w(total_load_w: float, reserve: float = 0.25) -> float:
    return total_load_w * (1.0 + reserve)


def line_current_a(power_w: float, line_v: float) -> float:
    return power_w / line_v


def line_min_impedance_ohm(total_load_w: float, line_v: float) -> float:
    return line_v ** 2 / total_load_w


def circuit_capacity_w(breaker_a: float, voltage_v: float, derate: float = 0.8) -> float:
    """Capacidad continua de un circuito (regla del 80 %)."""
    return breaker_a * voltage_v * derate


def amp_mains_draw_w(amp_total_w: float, efficiency: float = 0.65, duty: float = 0.33) -> float:
    """Consumo de red estimado de un amplificador con musica (duty ~1/3 de potencia nominal)."""
    return amp_total_w * duty / efficiency
