# Concierto Rock - Sala 3000 pax
Tipo: **concierto** | Fecha: 2026-01-12 | Version: 1.0

## Resumen de validacion
OK: 11 | AVISOS: 2 | ERRORES: 0

## Hallazgos
- [AVISO] cable MAIN-L: perdida 0.54 dB (30 m, 4 mm2, 4.0 ohm); objetivo <= 0.5 dB
- [AVISO] RF: 4 canales RF: realizar coordinacion de frecuencias in situ
- [OK] altavoz MAIN-L: 1000 W por altavoz vs RMS 600 W
- [OK] altavoz SUB-L: 4000 W por altavoz vs RMS 1600 W
- [OK] cable SUB-L: perdida 0.31 dB (25 m, 6 mm2, 4.0 ohm); objetivo <= 0.5 dB
- [OK] altavoz FF-1: 600 W por altavoz vs RMS 300 W
- [OK] cable FF-1: perdida 0.22 dB (15 m, 2.5 mm2, 8.0 ohm); objetivo <= 0.5 dB
- [OK] altavoz WEDGE-1: 600 W por altavoz vs RMS 400 W
- [OK] cable WEDGE-1: perdida 0.22 dB (15 m, 2.5 mm2, 8.0 ohm); objetivo <= 0.5 dB
- [OK] energia: demanda estimada 21277 W vs capacidad (80 %) 23552 W en 4 circuito(s)
- [OK] tierra: resistencia de tierra 3.5 ohm (objetivo <= 5)
- [OK] consola: 9/48 entradas usadas
- [OK] cobertura main: a 35 m: SPL pico alcanzable 108.9 dB vs objetivo 100+8 dB headroom (potencia necesaria 966 W por caja, 8 cajas)

## Diagrama de bloques
```mermaid
flowchart LR
    SRC["Fuentes (9 CH)"] --> SB["Stagebox 32/16"]
    SB -->|Dante| FOH["Digico SD9 (FOH)"]
    FOH --> DSP["Procesador de sistema / DSP"]
    DSP -->|XLR| AMP_MAIN["Ampli 4 canales 4x2000W@4ohm"]
    DSP -->|XLR| AMP_SUB["Ampli 2 canales 2x4000W@4ohm"]
    DSP -->|XLR| AMP_MON["Ampli 4 canales 4x1000W@8ohm"]
    AMP_MAIN -->|Speakon| MAIN_L["MAIN-L: Line array 8 cajas x8"]
    AMP_SUB -->|Speakon| SUB_L["SUB-L: Sub 18'' doble x4"]
    AMP_MON -->|Speakon| FF_1["FF-1: Front fill compacto x4"]
    AMP_MON -->|Speakon| WEDGE_1["WEDGE-1: Wedge 12'' x4"]
    FOH --> MON["Consola de monitores"] --> IEM["IEM RF x4"]
```

## Altavoces y amplificacion
| ID | Rol | Modelo | Cant. | Sens. dB | RMS W | Ohm | Ampli |
|---|---|---|---|---|---|---|---|
| MAIN-L | main | Line array 8 cajas | 8 | 100 | 600 | 8 | AMP-MAIN |
| SUB-L | sub | Sub 18'' doble | 4 | 98 | 1600 | 4 | AMP-SUB |
| FF-1 | front_fill | Front fill compacto | 4 | 95 | 300 | 8 | AMP-MON |
| WEDGE-1 | monitor | Wedge 12'' | 4 | 97 | 400 | 8 | AMP-MON |

## Retardos (alineacion de tiempo)
| ID | Rol | Dist. m | Delay ms | Nota |
|---|---|---|---|---|
| FF-1 | front_fill | 3 | 8.7 | sin offset Haas; ajustar a oido/medicion |
| subs | sub | 6.02 | 17.5 | alineacion sub-main (verificar con medicion de fase) |

## Input list
| CH | Fuente | Mic/DI | Tipo | 48V | Soporte | Posicion | Notas |
|---|---|---|---|---|---|---|---|
| 1 | Bombo in | Beta 91A | mic | +48 | interno |  |  |
| 2 | Bombo out | Beta 52A | mic |  | corto |  |  |
| 3 | Caja | SM57 | mic |  | clip |  |  |
| 4 | OH L | KSM137 | mic_condensador | +48 | jirafa |  |  |
| 5 | OH R | KSM137 | mic_condensador | +48 | jirafa |  |  |
| 6 | Bajo DI | Radial JDI | di |  |  |  |  |
| 7 | Guitarra | SM57 | mic |  | corto |  |  |
| 8 | Voz principal | SM58 / Beta 58 | mic |  | jirafa |  |  |
| 9 | Coro 1 | SM58 | mic |  | jirafa |  |  |

## Patch list
| CH | Stagebox | Fuente | Consola |
|---|---|---|---|
| 1 | Stagebox 32/16 IN 1 | Bombo in | Digico SD9 (FOH) CH1 |
| 2 | Stagebox 32/16 IN 2 | Bombo out | Digico SD9 (FOH) CH2 |
| 3 | Stagebox 32/16 IN 3 | Caja | Digico SD9 (FOH) CH3 |
| 4 | Stagebox 32/16 IN 4 | OH L | Digico SD9 (FOH) CH4 |
| 5 | Stagebox 32/16 IN 5 | OH R | Digico SD9 (FOH) CH5 |
| 6 | Stagebox 32/16 IN 6 | Bajo DI | Digico SD9 (FOH) CH6 |
| 7 | Stagebox 32/16 IN 7 | Guitarra | Digico SD9 (FOH) CH7 |
| 8 | Stagebox 32/16 IN 8 | Voz principal | Digico SD9 (FOH) CH8 |
| 9 | Stagebox 32/16 IN 9 | Coro 1 | Digico SD9 (FOH) CH9 |

## Cableado de senal
```mermaid
flowchart LR
    CH1_Bombo_in["CH1 Bombo in"] -->|"mic-xlr-balanceado, 10 m"| Stagebox_32_16_IN_1["Stagebox 32/16 IN 1"]
    CH2_Bombo_out["CH2 Bombo out"] -->|"mic-xlr-balanceado, 10 m"| Stagebox_32_16_IN_2["Stagebox 32/16 IN 2"]
    CH3_Caja["CH3 Caja"] -->|"mic-xlr-balanceado, 10 m"| Stagebox_32_16_IN_3["Stagebox 32/16 IN 3"]
    CH4_OH_L["CH4 OH L"] -->|"mic-xlr-balanceado, 10 m"| Stagebox_32_16_IN_4["Stagebox 32/16 IN 4"]
    CH5_OH_R["CH5 OH R"] -->|"mic-xlr-balanceado, 10 m"| Stagebox_32_16_IN_5["Stagebox 32/16 IN 5"]
    CH6_Bajo_DI["CH6 Bajo DI"] -->|"instrumento-ts, 2 m"| Radial_JDI__CH6_["Radial JDI (CH6)"]
    Radial_JDI__CH6_["Radial JDI (CH6)"] -->|"mic-xlr-balanceado, 10 m"| Stagebox_32_16_IN_6["Stagebox 32/16 IN 6"]
    CH7_Guitarra["CH7 Guitarra"] -->|"mic-xlr-balanceado, 10 m"| Stagebox_32_16_IN_7["Stagebox 32/16 IN 7"]
    CH8_Voz_principal["CH8 Voz principal"] -->|"mic-xlr-balanceado, 10 m"| Stagebox_32_16_IN_8["Stagebox 32/16 IN 8"]
    CH9_Coro_1["CH9 Coro 1"] -->|"mic-xlr-balanceado, 10 m"| Stagebox_32_16_IN_9["Stagebox 32/16 IN 9"]
    Stagebox_32_16["Stagebox 32/16"] -->|"cat6-ethercon, 50 m"| Digico_SD9__FOH_["Digico SD9 (FOH)"]
    Digico_SD9__FOH_["Digico SD9 (FOH)"] -->|"aes-ebu-xlr, 5 m"| Procesador___DSP["Procesador / DSP"]
    Procesador___DSP["Procesador / DSP"] -->|"mic-xlr-balanceado x4, 5 m"| AMP_MAIN["AMP-MAIN"]
    Procesador___DSP["Procesador / DSP"] -->|"mic-xlr-balanceado x2, 5 m"| AMP_SUB["AMP-SUB"]
    Procesador___DSP["Procesador / DSP"] -->|"mic-xlr-balanceado x4, 5 m"| AMP_MON["AMP-MON"]
    AMP_MAIN["AMP-MAIN"] -->|"altavoz-8x4-nl8, 30 m"| MAIN_L__Line_array_8_cajas_["MAIN-L (Line array 8 cajas)"]
    AMP_SUB["AMP-SUB"] -->|"altavoz-4x6-nl4, 25 m"| SUB_L__Sub_18___doble_["SUB-L (Sub 18'' doble)"]
    AMP_MON["AMP-MON"] -->|"altavoz-2x2.5-nl2, 15 m"| FF_1__Front_fill_compacto_["FF-1 (Front fill compacto)"]
    AMP_MON["AMP-MON"] -->|"altavoz-8x2.5-nl8, 15 m"| WEDGE_1__Wedge_12___["WEDGE-1 (Wedge 12'')"]
```

## Red de audio
```mermaid
flowchart LR
    Stagebox_32_16["Stagebox 32/16"] -->|"cat6-ethercon, 5 m"| Switch_de_red["Switch de red"]
    Switch_de_red["Switch de red"] -->|"cat6-ethercon, 50 m"| Digico_SD9__FOH_["Digico SD9 (FOH)"]
```

## Distribucion electrica
```mermaid
flowchart TB
    Acometida["Acometida"] -->|"potencia-5x6-cee32, 20 m"| Distribucion["Distribucion"]
    Distribucion["Distribucion"] -->|"potencia-3x2.5-schuko x2, 10 m"| AMP_MAIN["AMP-MAIN"]
    Distribucion["Distribucion"] -->|"potencia-3x2.5-schuko x2, 10 m"| AMP_SUB["AMP-SUB"]
    Distribucion["Distribucion"] -->|"potencia-3x2.5-schuko, 10 m"| AMP_MON["AMP-MON"]
    Distribucion["Distribucion"] -->|"potencia-3x1.5-schuko, 10 m"| Digico_SD9__FOH_["Digico SD9 (FOH)"]
    Distribucion["Distribucion"] -->|"potencia-3x1.5-schuko, 10 m"| Stagebox_32_16["Stagebox 32/16"]
```

## Lista de cables
_Longitudes no indicadas en el proyecto usan valores por defecto: confirmar en sitio._

| Vista | Origen | Destino | Cable | Conector A | Conector B | Long. m | Uds | Notas |
|---|---|---|---|---|---|---|---|---|
| senal | CH1 Bombo in | Stagebox 32/16 IN 1 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | +48 V |
| senal | CH2 Bombo out | Stagebox 32/16 IN 2 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH3 Caja | Stagebox 32/16 IN 3 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH4 OH L | Stagebox 32/16 IN 4 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | +48 V |
| senal | CH5 OH R | Stagebox 32/16 IN 5 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | +48 V |
| senal | CH6 Bajo DI | Radial JDI (CH6) | Cable instrumento TS-TS | Jack 6,3 mm TS | Jack 6,3 mm TS | 2 | 1 |  |
| senal | Radial JDI (CH6) | Stagebox 32/16 IN 6 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH7 Guitarra | Stagebox 32/16 IN 7 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH8 Voz principal | Stagebox 32/16 IN 8 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH9 Coro 1 | Stagebox 32/16 IN 9 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| red | Stagebox 32/16 | Switch de red | CAT6 etherCON apantallado | etherCON (RJ45 robusto) | etherCON (RJ45 robusto) | 5 | 1 |  |
| red | Switch de red | Digico SD9 (FOH) | CAT6 etherCON apantallado | etherCON (RJ45 robusto) | etherCON (RJ45 robusto) | 50 | 1 |  |
| senal | Digico SD9 (FOH) | Procesador / DSP | Cable AES/EBU 110 ohm | XLR 3 polos | XLR 3 polos | 5 | 1 | AES/EBU |
| senal | Procesador / DSP | AMP-MAIN | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 5 | 4 | 4 canal(es) |
| senal | Procesador / DSP | AMP-SUB | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 5 | 2 | 2 canal(es) |
| senal | Procesador / DSP | AMP-MON | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 5 | 4 | 4 canal(es) |
| senal | AMP-MAIN | MAIN-L (Line array 8 cajas) | Altavoz 8x4 mm2 con Speakon NL8 | Speakon NL8 | Speakon NL8 | 30 | 1 | 4 canal(es) |
| senal | AMP-SUB | SUB-L (Sub 18'' doble) | Altavoz 4x6 mm2 con Speakon NL4 | Speakon NL4 | Speakon NL4 | 25 | 1 | 2 canal(es) |
| senal | AMP-MON | FF-1 (Front fill compacto) | Altavoz 2x2,5 mm2 con Speakon NL2 | Speakon NL2 | Speakon NL2 | 15 | 1 | 1 canal(es) |
| senal | AMP-MON | WEDGE-1 (Wedge 12'') | Altavoz 8x2,5 mm2 con Speakon NL8 | Speakon NL8 | Speakon NL8 | 15 | 1 | 3 canal(es) |
| potencia | Acometida | Distribucion | Alimentacion 5x6 mm2 CEE 32 A trifasica | CEE 32 A trifasico | CEE 32 A trifasico | 20 | 1 | 230 V / 32 A x 4 circuito(s) |
| potencia | Distribucion | AMP-MAIN | Alimentacion 3x2,5 mm2 Schuko-powerCON | Schuko CEE 7/4 | powerCON (azul, entrada) | 10 | 2 | ~17.7 A por unidad |
| potencia | Distribucion | AMP-SUB | Alimentacion 3x2,5 mm2 Schuko-powerCON | Schuko CEE 7/4 | powerCON (azul, entrada) | 10 | 2 | ~17.7 A por unidad |
| potencia | Distribucion | AMP-MON | Alimentacion 3x2,5 mm2 Schuko-powerCON | Schuko CEE 7/4 | powerCON (azul, entrada) | 10 | 1 | ~8.8 A por unidad |
| potencia | Distribucion | Digico SD9 (FOH) | Alimentacion 3x1,5 mm2 Schuko-IEC | Schuko CEE 7/4 | IEC C13/C14 | 10 | 1 |  |
| potencia | Distribucion | Stagebox 32/16 | Alimentacion 3x1,5 mm2 Schuko-IEC | Schuko CEE 7/4 | IEC C13/C14 | 10 | 1 |  |
