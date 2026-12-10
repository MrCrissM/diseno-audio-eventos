# Buenas practicas (base de conocimiento del proyecto)

Resumen de practicas del sector que el motor de reglas (`rules.py`) aplica. Fuentes: Biamp (PAG/NAG, mix-minus, gain structure), Martin Audio, Wired White (SPL/headroom), IEC 60268-16 (STI).

## Documentos de un proyecto
Input list, stage plot, patch list, tech rider, diagrama de bloques del sistema. Los genera `audiodesign report`.

## Conciertos

| Tema | Regla | Formula / valor |
|---|---|---|
| SPL | Ley inversa del cuadrado | SPL = Sens + 10log(P) - 20log(d) (+10logN cajas, suma incoherente) |
| Perdida por distancia | -6 dB al duplicar distancia (point source); ~-3 dB line array | |
| Headroom | Pop/rock 6-10 dB, EDM 3-6, jazz/clasica 12-18, voz 10-12 | P = P0 * 10^(H/10) |
| Amplificador | 1x a 2x la potencia RMS (programa) del altavoz, con limitador | |
| Objetivo SPL promedio | Voz 85-90, pop/rock 95-100, EDM 100-110 dB | |
| Retardo | 2.9 ms/m a 20 C; c = 331.3 + 0.606 T | Torres: + 10-15 ms (Haas) |
| Subs | Cardioide (frente/atras invertido) si hay musicos en escenario; end-fire con espaciado ~ lambda/4 | Crossover 80-100 Hz |
| Alineacion sub-main | Retardo = distancia vectorial / c | |
| Ganancia | Nominal +4 dBu = -20 dBFS; ajustar gain sin fader, picos bajo clip | |
| Cable de altavoz | Perdida <= 0.5 dB; factor de amortiguamiento alto | R = 0.0172 * 2L / S |
| Energia | Breaker al 80 %; amplis consumen ~1/3 de su potencia nominal con musica; tierra <= 5 ohm; separar audio de luces | |
| Redes | Dante (512 ch, ~250 us), AES67 (interop), MADI (64 ch, fibra 2 km) | |
| Monitoreo | Wedges 300-1000 W, IEM con coordinacion de frecuencias RF | |

## Conferencias

| Tema | Regla | Formula / valor |
|---|---|---|
| Realimentacion | PAG - NAG >= 0 dB | PAG = 20log(D0 D1 / D2 D4) - 10log(NOM) - 6 ; NAG = 20log(D0/D3) |
| NOM | -3 dB por duplicar micros abiertos; limitar al ~20 %; automezclador | |
| Microfonos | Lo mas cerca de la fuente (D4 0.15-0.5 m), cardioide, alejados del altavoz; gooseneck > techo | |
| Inteligibilidad | STI >= 0.60 (>= 0.75 premium); RT60 0.5-0.8 s | RT60 = 0.161 V / A |
| Distancia critica | Dc = 0.057 sqrt(Q V / RT60); altavoces con oyente a <= 1.5 Dc | |
| Linea 70/100 V | Carga = suma de taps; ampli +25 %; corriente = P/V | |
| Audioconferencia | Mix-minus + AEC obligatorios | |
| DSP | HPF 80-100 Hz, compresor 4:1 a 8:1, AEC < 50 ms, limitador | |
| Interpretacion | Cabina RT60 0.4-0.6 s, ruido < 40 dB, latencia < 100 ms | |

## Lineas de iteracion previstas
- Biblioteca de equipos reales (datasheets) en lugar de valores genericos.
- Calculo de cobertura 2D y mapa de SPL.
- Presupuesto de latencia de red y calculo de budget de PoE/switches Dante.
- Exportacion a PDF/DOCX.
