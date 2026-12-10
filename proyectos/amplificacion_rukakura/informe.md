# Amplificacion Rukakura
Tipo: **concierto** | Fecha:  | Version: 0.1

## Resumen de validacion
OK: 19 | AVISOS: 7 | ERRORES: 0

## Hallazgos
- [AVISO] energia: sin datos de distribucion electrica
- [AVISO] retardo en cadena: EXT-L necesita ~57 ms de retardo (16 m de los main) pero recibe la senal sin retardo de MAIN-L por la cadena THRU; alimentarla desde una salida propia del stagebox con retardo
- [AVISO] retardo en cadena: EXT-R necesita ~57 ms de retardo (16 m de los main) pero recibe la senal sin retardo de MAIN-R por la cadena THRU; alimentarla desde una salida propia del stagebox con retardo
- [AVISO] audiencia: 1000 personas en ~352 m2 de zona de publico: 2.8 personas por m2; confirmar el aforo permitido y las vias de evacuacion
- [AVISO] audiencia cercana: a 2 m de MAIN-L: hasta 121 dB SPL pico (maximo del equipo, campo libre); limitar el nivel en el bus de salida y revisar la normativa local de niveles
- [AVISO] subs: definir si arreglo es cardioide (recomendado si hay escenario con musicos cerca)
- [AVISO] subs: faltan sub_a_main_horizontal_m / vertical_m para calcular alineacion
- [OK] altavoz MAIN-L: autoamplificado: no requiere amplificador externo
- [OK] altavoz PEG-L: autoamplificado: no requiere amplificador externo
- [OK] altavoz LAT-L: autoamplificado: no requiere amplificador externo
- [OK] altavoz EXT-L: autoamplificado: no requiere amplificador externo
- [OK] altavoz MAIN-R: autoamplificado: no requiere amplificador externo
- [OK] altavoz PEG-R: autoamplificado: no requiere amplificador externo
- [OK] altavoz LAT-R: autoamplificado: no requiere amplificador externo
- [OK] altavoz EXT-R: autoamplificado: no requiere amplificador externo
- [OK] altavoz SUB-L: 500 W por altavoz vs RMS 500 W
- [OK] altavoz SUB-R: 500 W por altavoz vs RMS 500 W
- [OK] consola: 26/40 entradas usadas
- [OK] AES50: 40 entradas de stagebox sobre un enlace AES50 en cascada (limite 48 canales por enlace a 48 kHz)
- [OK] salidas stagebox: 14 de 16 salidas de S32 usadas, 2 libres (2 cadena(s) de cajas activas + 2 entrada(s) de ampli + 10 mezclas IEM); dar salida propia a 2 caja(s) con retardo dejaria 0 libres
- [OK] techo: altura del techo 15 m en el centro y 5 m en los extremos (frente y fondo); volumen aproximado 5760 m3; 5.8 m3 por persona
- [OK] posiciones: musicos en el piso, fuera del escenario (a la izquierda, vistos desde la FOH), separados de el por 1.0 m
- [OK] X32 Compact: a 2.0 m de la X32 FOH (por detras y a la derecha, junto a la entrada); el cable AES50 de la copia debe cubrir esa distancia con holgura
- [OK] cobertura main: a 18 m: SPL pico alcanzable 107.4 dB vs objetivo 90+12 dB headroom (suma incoherente de 4 cajas con el SPL maximo del fabricante, campo libre)
- [OK] geometria: local 32 x 18 m: la esquina mas lejana esta a 24 m del centro del escenario (distancia_max_audiencia_m = 18 m); la cobertura lateral queda a cargo de LAT-L, EXT-L, LAT-R, EXT-R
- [OK] IEM cableado: 10 mezclas con capacidad 10 canales

## Medidas y ubicaciones del local
| Elemento | Medida y ubicacion |
|---|---|
| Local | 32 x 18 m (aproximado) |
| Altura del techo | 15 m en el centro, bajando hasta 5 m en los extremos (frente y fondo) |
| Volumen aproximado | 5760 m3 |
| Escenario | 3 x 2 m, al centro (desde x = 14.5 m); solo lo ocupa el pulpito |
| Pulpito | x = 16 m, y = 1 m, sobre el escenario |
| Zona de musicos | 4.5 x 5 m en el piso (x = 9 m, y = 0 m), a la izquierda del escenario vista desde la FOH, fuera de el y separada 1 m |
| Stagebox | x = 8.2 m, y = 0.6 m, junto a los musicos |
| X32 FOH | x = 16 m, y = 16 m, a 15 m del pulpito hacia el fondo |
| X32 Compact (transmision) | x = 17.4 m, y = 17.4 m, a 2.0 m de la FOH (por detras y a la derecha, junto a la entrada central) |
| Audiencia | 1000 personas, a 2 m o mas de musicos y altavoces |

## Diagrama de bloques
```mermaid
flowchart LR
    SRC["Fuentes (18 CH)"] --> SB["S32"]
    SRCX0["Fuentes SD8 (bateria) (8 CH)"] --> SBX0["SD8 (bateria)"]
    SBX0 -->|AES50| SB
    SB -->|AES50| FOH["X32 (FOH)"]
    FOH -->|AES50| CX0["X32 Compact (transmision en vivo)"]
    SB -->|XLR| AMP_SUB["Crest Audio Crest 2 canales (modelo por confirmar)"]
    SB -->|XLR| MAIN_L["MAIN-L: JBL EON615 (autoamplificado) x1"]
    MAIN_L -->|THRU XLR| PEG_L["PEG-L: JBL EON612 (autoamplificado) x1"]
    PEG_L -->|THRU XLR| LAT_L["LAT-L: JBL EON612 (autoamplificado) x1"]
    LAT_L -->|THRU XLR| EXT_L["EXT-L: JBL EON510 (autoamplificado) x1"]
    SB -->|XLR| MAIN_R["MAIN-R: JBL EON615 (autoamplificado) x1"]
    MAIN_R -->|THRU XLR| PEG_R["PEG-R: JBL EON612 (autoamplificado) x1"]
    PEG_R -->|THRU XLR| LAT_R["LAT-R: JBL EON612 (autoamplificado) x1"]
    LAT_R -->|THRU XLR| EXT_R["EXT-R: JBL EON510 (autoamplificado) x1"]
    AMP_SUB -->|Speakon| SUB_L["SUB-L: Wharfedale Pro Impact X18B (sub pasivo) x1"]
    AMP_SUB -->|Speakon| SUB_R["SUB-R: Wharfedale Pro Impact X18B (sub pasivo) x1"]
    SB -->|8 mezclas| IEMAMP["Behringer HA8000"] --> IEM["IEM cableado"]
    SB -->|2 mezclas| IEMIND["2 amplificadores individuales"] --> IEM
```

## Altavoces y amplificacion
| ID | Rol | Modelo | Cant. | Sens. dB | RMS W | Ohm | Ampli |
|---|---|---|---|---|---|---|---|
| MAIN-L | main | JBL EON615 (autoamplificado) | 1 | 98 | 500 | 8 | - |
| PEG-L | main | JBL EON612 (autoamplificado) | 1 | 96 | 500 | 8 | - |
| LAT-L | out_fill | JBL EON612 (autoamplificado) | 1 | 96 | 500 | 8 | - |
| EXT-L | out_fill | JBL EON510 (autoamplificado) | 1 | 97 | 280 | 8 | - |
| MAIN-R | main | JBL EON615 (autoamplificado) | 1 | 98 | 500 | 8 | - |
| PEG-R | main | JBL EON612 (autoamplificado) | 1 | 96 | 500 | 8 | - |
| LAT-R | out_fill | JBL EON612 (autoamplificado) | 1 | 96 | 500 | 8 | - |
| EXT-R | out_fill | JBL EON510 (autoamplificado) | 1 | 97 | 280 | 8 | - |
| SUB-L | sub | Wharfedale Pro Impact X18B (sub pasivo) | 1 | 100 | 500 | 4 | AMP-SUB |
| SUB-R | sub | Wharfedale Pro Impact X18B (sub pasivo) | 1 | 100 | 500 | 4 | AMP-SUB |

## Retardos (alineacion de tiempo)
| ID | Rol | Dist. m | Delay ms | Nota |
|---|---|---|---|---|
| EXT-L | out_fill | 16 | 56.6 | incluye +10 ms Haas |
| EXT-R | out_fill | 16 | 56.6 | incluye +10 ms Haas |

## Input list
| CH | Fuente | Mic/DI | Tipo | 48V | Soporte | Posicion | Notas |
|---|---|---|---|---|---|---|---|
| 1 | Voz principal 1 | Shure SM58 | mic |  |  |  |  |
| 2 | Voz principal 2 | Shure SM58 | mic |  |  |  |  |
| 3 | Coro 1 | Shure SM58 | mic |  |  |  |  |
| 4 | Coro 2 | Shure SM58 | mic |  |  |  |  |
| 5 | Coro 3 | Shure SM58 | mic |  |  |  |  |
| 6 | Coordinador/a (inalambrico) | Sennheiser ew 100 G3 (mano) | mic |  |  |  | receptor en escenario (junto al pulpito); salida XLR por confirmar |
| 7 | Predicador (diadema inalambrica) | Shure GLX-D con diadema | mic |  |  |  | modelo de diadema y receptor por confirmar |
| 8 | Bajo | Aguilar Tone Hammer | di |  |  |  | requiere fuente de 18 V |
| 9 | Guitarra electrica | Shure SM57 | mic |  |  |  |  |
| 10 | Guitarra electroacustica 1 | Generico DI pasiva | di |  |  |  |  |
| 11 | Guitarra electroacustica 2 | Generico DI pasiva | di |  |  |  |  |
| 12 | Guitarra electroacustica 3 | Generico DI pasiva | di |  |  |  |  |
| 13 | Teclado L | Generico DI pasiva | di |  |  |  | estereo: cable de instrumento a la caja y XLR al S32 |
| 14 | Teclado R | Generico DI pasiva | di |  |  |  | estereo: cable de instrumento a la caja y XLR al S32 |
| 15 | Charango (linea) | Generico DI pasiva | di |  |  |  | entra por linea con caja directa |
| 16 | Percusion (M3) - cantidad por confirmar | RODE M3 | mic_condensador | +48 |  |  |  |
| 17 | Bronces (M3) - cantidad por confirmar | RODE M3 | mic_condensador | +48 |  |  |  |
| 18 | Vientos (M3) - cantidad por confirmar | RODE M3 | mic_condensador | +48 |  |  |  |
| 19 | Bombo | Shure PGA52 | mic |  |  |  |  |
| 20 | Caja | Shure SM57 | mic |  |  |  |  |
| 21 | Hi-hat | Shure PGA57 | mic |  |  |  | modelo PGA por confirmar |
| 22 | Tom 1 | Shure PGA56 | mic |  |  |  | modelo PGA por confirmar |
| 23 | Tom 2 | Shure PGA56 | mic |  |  |  | modelo PGA por confirmar |
| 24 | Tom de piso | Shure PGA56 | mic |  |  |  | modelo PGA por confirmar |
| 25 | Overhead L | RODE M3 | mic_condensador | +48 |  |  |  |
| 26 | Overhead R | RODE M3 | mic_condensador | +48 |  |  |  |

## Patch list
| CH | Stagebox | Fuente | Consola |
|---|---|---|---|
| 1 | S32 IN 1 | Voz principal 1 | X32 (FOH) CH1 |
| 2 | S32 IN 2 | Voz principal 2 | X32 (FOH) CH2 |
| 3 | S32 IN 3 | Coro 1 | X32 (FOH) CH3 |
| 4 | S32 IN 4 | Coro 2 | X32 (FOH) CH4 |
| 5 | S32 IN 5 | Coro 3 | X32 (FOH) CH5 |
| 6 | S32 IN 6 | Coordinador/a (inalambrico) | X32 (FOH) CH6 |
| 7 | S32 IN 7 | Predicador (diadema inalambrica) | X32 (FOH) CH7 |
| 8 | S32 IN 8 | Bajo | X32 (FOH) CH8 |
| 9 | S32 IN 9 | Guitarra electrica | X32 (FOH) CH9 |
| 10 | S32 IN 10 | Guitarra electroacustica 1 | X32 (FOH) CH10 |
| 11 | S32 IN 11 | Guitarra electroacustica 2 | X32 (FOH) CH11 |
| 12 | S32 IN 12 | Guitarra electroacustica 3 | X32 (FOH) CH12 |
| 13 | S32 IN 13 | Teclado L | X32 (FOH) CH13 |
| 14 | S32 IN 14 | Teclado R | X32 (FOH) CH14 |
| 15 | S32 IN 15 | Charango (linea) | X32 (FOH) CH15 |
| 16 | S32 IN 16 | Percusion (M3) - cantidad por confirmar | X32 (FOH) CH16 |
| 17 | S32 IN 17 | Bronces (M3) - cantidad por confirmar | X32 (FOH) CH17 |
| 18 | S32 IN 18 | Vientos (M3) - cantidad por confirmar | X32 (FOH) CH18 |
| 19 | SD8 IN 1 | Bombo | X32 (FOH) CH19 |
| 20 | SD8 IN 2 | Caja | X32 (FOH) CH20 |
| 21 | SD8 IN 3 | Hi-hat | X32 (FOH) CH21 |
| 22 | SD8 IN 4 | Tom 1 | X32 (FOH) CH22 |
| 23 | SD8 IN 5 | Tom 2 | X32 (FOH) CH23 |
| 24 | SD8 IN 6 | Tom de piso | X32 (FOH) CH24 |
| 25 | SD8 IN 7 | Overhead L | X32 (FOH) CH25 |
| 26 | SD8 IN 8 | Overhead R | X32 (FOH) CH26 |

## Cableado de senal
```mermaid
flowchart LR
    CH1_Voz_principal_1["CH1 Voz principal 1"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_1["S32 IN 1"]
    CH2_Voz_principal_2["CH2 Voz principal 2"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_2["S32 IN 2"]
    CH3_Coro_1["CH3 Coro 1"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_3["S32 IN 3"]
    CH4_Coro_2["CH4 Coro 2"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_4["S32 IN 4"]
    CH5_Coro_3["CH5 Coro 3"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_5["S32 IN 5"]
    CH6_Coordinador_a__inalambrico_["CH6 Coordinador/a (inalambrico)"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_6["S32 IN 6"]
    CH7_Predicador__diadema_inalambrica_["CH7 Predicador (diadema inalambrica)"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_7["S32 IN 7"]
    CH8_Bajo["CH8 Bajo"] -->|"instrumento-ts, 2 m"| Aguilar_Tone_Hammer__CH8_["Aguilar Tone Hammer (CH8)"]
    Aguilar_Tone_Hammer__CH8_["Aguilar Tone Hammer (CH8)"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_8["S32 IN 8"]
    CH9_Guitarra_electrica["CH9 Guitarra electrica"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_9["S32 IN 9"]
    CH10_Guitarra_electroacustica_1["CH10 Guitarra electroacustica 1"] -->|"instrumento-ts, 2 m"| Generico_DI_pasiva__CH10_["Generico DI pasiva (CH10)"]
    Generico_DI_pasiva__CH10_["Generico DI pasiva (CH10)"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_10["S32 IN 10"]
    CH11_Guitarra_electroacustica_2["CH11 Guitarra electroacustica 2"] -->|"instrumento-ts, 2 m"| Generico_DI_pasiva__CH11_["Generico DI pasiva (CH11)"]
    Generico_DI_pasiva__CH11_["Generico DI pasiva (CH11)"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_11["S32 IN 11"]
    CH12_Guitarra_electroacustica_3["CH12 Guitarra electroacustica 3"] -->|"instrumento-ts, 2 m"| Generico_DI_pasiva__CH12_["Generico DI pasiva (CH12)"]
    Generico_DI_pasiva__CH12_["Generico DI pasiva (CH12)"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_12["S32 IN 12"]
    CH13_Teclado_L["CH13 Teclado L"] -->|"instrumento-ts, 2 m"| Generico_DI_pasiva__CH13_["Generico DI pasiva (CH13)"]
    Generico_DI_pasiva__CH13_["Generico DI pasiva (CH13)"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_13["S32 IN 13"]
    CH14_Teclado_R["CH14 Teclado R"] -->|"instrumento-ts, 2 m"| Generico_DI_pasiva__CH14_["Generico DI pasiva (CH14)"]
    Generico_DI_pasiva__CH14_["Generico DI pasiva (CH14)"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_14["S32 IN 14"]
    CH15_Charango__linea_["CH15 Charango (linea)"] -->|"instrumento-ts, 2 m"| Generico_DI_pasiva__CH15_["Generico DI pasiva (CH15)"]
    Generico_DI_pasiva__CH15_["Generico DI pasiva (CH15)"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_15["S32 IN 15"]
    CH16_Percusion__M3____cantidad_por_confirmar["CH16 Percusion (M3) - cantidad por confirmar"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_16["S32 IN 16"]
    CH17_Bronces__M3____cantidad_por_confirmar["CH17 Bronces (M3) - cantidad por confirmar"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_17["S32 IN 17"]
    CH18_Vientos__M3____cantidad_por_confirmar["CH18 Vientos (M3) - cantidad por confirmar"] -->|"mic-xlr-balanceado, 10 m"| S32_IN_18["S32 IN 18"]
    CH19_Bombo["CH19 Bombo"] -->|"mic-xlr-balanceado, 10 m"| SD8_IN_1["SD8 IN 1"]
    CH20_Caja["CH20 Caja"] -->|"mic-xlr-balanceado, 10 m"| SD8_IN_2["SD8 IN 2"]
    CH21_Hi_hat["CH21 Hi-hat"] -->|"mic-xlr-balanceado, 10 m"| SD8_IN_3["SD8 IN 3"]
    CH22_Tom_1["CH22 Tom 1"] -->|"mic-xlr-balanceado, 10 m"| SD8_IN_4["SD8 IN 4"]
    CH23_Tom_2["CH23 Tom 2"] -->|"mic-xlr-balanceado, 10 m"| SD8_IN_5["SD8 IN 5"]
    CH24_Tom_de_piso["CH24 Tom de piso"] -->|"mic-xlr-balanceado, 10 m"| SD8_IN_6["SD8 IN 6"]
    CH25_Overhead_L["CH25 Overhead L"] -->|"mic-xlr-balanceado, 10 m"| SD8_IN_7["SD8 IN 7"]
    CH26_Overhead_R["CH26 Overhead R"] -->|"mic-xlr-balanceado, 10 m"| SD8_IN_8["SD8 IN 8"]
    S32["S32"] -->|"cat5e-rj45, 20 m"| X32__FOH_["X32 (FOH)"]
    S32__salidas_["S32 (salidas)"] -->|"mic-xlr-balanceado x2, 5 m"| AMP_SUB["AMP-SUB"]
    S32__salidas_["S32 (salidas)"] -->|"mic-xlr-balanceado, 10 m"| MAIN_L__JBL_EON615__autoamplificado__["MAIN-L (JBL EON615 (autoamplificado))"]
    MAIN_L__JBL_EON615__autoamplificado__["MAIN-L (JBL EON615 (autoamplificado))"] -->|"mic-xlr-balanceado, 10 m"| PEG_L__JBL_EON612__autoamplificado__["PEG-L (JBL EON612 (autoamplificado))"]
    PEG_L__JBL_EON612__autoamplificado__["PEG-L (JBL EON612 (autoamplificado))"] -->|"mic-xlr-balanceado, 10 m"| LAT_L__JBL_EON612__autoamplificado__["LAT-L (JBL EON612 (autoamplificado))"]
    LAT_L__JBL_EON612__autoamplificado__["LAT-L (JBL EON612 (autoamplificado))"] -->|"mic-xlr-balanceado, 10 m"| EXT_L__JBL_EON510__autoamplificado__["EXT-L (JBL EON510 (autoamplificado))"]
    S32__salidas_["S32 (salidas)"] -->|"mic-xlr-balanceado, 10 m"| MAIN_R__JBL_EON615__autoamplificado__["MAIN-R (JBL EON615 (autoamplificado))"]
    MAIN_R__JBL_EON615__autoamplificado__["MAIN-R (JBL EON615 (autoamplificado))"] -->|"mic-xlr-balanceado, 10 m"| PEG_R__JBL_EON612__autoamplificado__["PEG-R (JBL EON612 (autoamplificado))"]
    PEG_R__JBL_EON612__autoamplificado__["PEG-R (JBL EON612 (autoamplificado))"] -->|"mic-xlr-balanceado, 10 m"| LAT_R__JBL_EON612__autoamplificado__["LAT-R (JBL EON612 (autoamplificado))"]
    LAT_R__JBL_EON612__autoamplificado__["LAT-R (JBL EON612 (autoamplificado))"] -->|"mic-xlr-balanceado, 10 m"| EXT_R__JBL_EON510__autoamplificado__["EXT-R (JBL EON510 (autoamplificado))"]
    AMP_SUB["AMP-SUB"] -->|"altavoz-2x2.5-nl2, 15 m"| SUB_L__Wharfedale_Pro_Impact_X18B__sub_pasivo__["SUB-L (Wharfedale Pro Impact X18B (sub pasivo))"]
    AMP_SUB["AMP-SUB"] -->|"altavoz-2x2.5-nl2, 15 m"| SUB_R__Wharfedale_Pro_Impact_X18B__sub_pasivo__["SUB-R (Wharfedale Pro Impact X18B (sub pasivo))"]
    S32__salidas_["S32 (salidas)"] -->|"linea-trs-balanceado x8, 10 m"| Behringer_HA8000["Behringer HA8000"]
    S32__salidas_["S32 (salidas)"] -->|"linea-trs-balanceado x2, 10 m"| 2_amplificadores_individuales["2 amplificadores individuales"]
    X32__FOH_["X32 (FOH)"] -->|"cat5e-rj45, 5 m"| X32_Compact__transmision_en_vivo_["X32 Compact (transmision en vivo)"]
    S32["S32"] -->|"cat5e-rj45, 10 m"| SD8__bateria_["SD8 (bateria)"]
```

## Red de audio
```mermaid
flowchart LR
    S32["S32"] -->|"cat5e-rj45, 20 m"| X32__FOH_["X32 (FOH)"]
    X32__FOH_["X32 (FOH)"] -->|"cat5e-rj45, 5 m"| X32_Compact__transmision_en_vivo_["X32 Compact (transmision en vivo)"]
    S32["S32"] -->|"cat5e-rj45, 10 m"| SD8__bateria_["SD8 (bateria)"]
```

## Lista de cables
_Longitudes no indicadas en el proyecto usan valores por defecto: confirmar en sitio._

| Vista | Origen | Destino | Cable | Conector A | Conector B | Long. m | Uds | Notas |
|---|---|---|---|---|---|---|---|---|
| senal | CH1 Voz principal 1 | S32 IN 1 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH2 Voz principal 2 | S32 IN 2 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH3 Coro 1 | S32 IN 3 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH4 Coro 2 | S32 IN 4 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH5 Coro 3 | S32 IN 5 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH6 Coordinador/a (inalambrico) | S32 IN 6 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH7 Predicador (diadema inalambrica) | S32 IN 7 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH8 Bajo | Aguilar Tone Hammer (CH8) | Cable instrumento TS-TS | Jack 6,3 mm TS | Jack 6,3 mm TS | 2 | 1 |  |
| senal | Aguilar Tone Hammer (CH8) | S32 IN 8 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH9 Guitarra electrica | S32 IN 9 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH10 Guitarra electroacustica 1 | Generico DI pasiva (CH10) | Cable instrumento TS-TS | Jack 6,3 mm TS | Jack 6,3 mm TS | 2 | 1 |  |
| senal | Generico DI pasiva (CH10) | S32 IN 10 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH11 Guitarra electroacustica 2 | Generico DI pasiva (CH11) | Cable instrumento TS-TS | Jack 6,3 mm TS | Jack 6,3 mm TS | 2 | 1 |  |
| senal | Generico DI pasiva (CH11) | S32 IN 11 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH12 Guitarra electroacustica 3 | Generico DI pasiva (CH12) | Cable instrumento TS-TS | Jack 6,3 mm TS | Jack 6,3 mm TS | 2 | 1 |  |
| senal | Generico DI pasiva (CH12) | S32 IN 12 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH13 Teclado L | Generico DI pasiva (CH13) | Cable instrumento TS-TS | Jack 6,3 mm TS | Jack 6,3 mm TS | 2 | 1 |  |
| senal | Generico DI pasiva (CH13) | S32 IN 13 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH14 Teclado R | Generico DI pasiva (CH14) | Cable instrumento TS-TS | Jack 6,3 mm TS | Jack 6,3 mm TS | 2 | 1 |  |
| senal | Generico DI pasiva (CH14) | S32 IN 14 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH15 Charango (linea) | Generico DI pasiva (CH15) | Cable instrumento TS-TS | Jack 6,3 mm TS | Jack 6,3 mm TS | 2 | 1 |  |
| senal | Generico DI pasiva (CH15) | S32 IN 15 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH16 Percusion (M3) - cantidad por confirmar | S32 IN 16 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | +48 V |
| senal | CH17 Bronces (M3) - cantidad por confirmar | S32 IN 17 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | +48 V |
| senal | CH18 Vientos (M3) - cantidad por confirmar | S32 IN 18 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | +48 V |
| senal | CH19 Bombo | SD8 IN 1 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH20 Caja | SD8 IN 2 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH21 Hi-hat | SD8 IN 3 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH22 Tom 1 | SD8 IN 4 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH23 Tom 2 | SD8 IN 5 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH24 Tom de piso | SD8 IN 6 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 |  |
| senal | CH25 Overhead L | SD8 IN 7 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | +48 V |
| senal | CH26 Overhead R | SD8 IN 8 | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | +48 V |
| senal | S32 | X32 (FOH) | CAT5e RJ45 | RJ45 (Ethernet) | RJ45 (Ethernet) | 20 | 1 | aes50 |
| senal | S32 (salidas) | AMP-SUB | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 5 | 2 | 2 canal(es) |
| senal | S32 (salidas) | MAIN-L (JBL EON615 (autoamplificado)) | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | autoamplificado |
| senal | MAIN-L (JBL EON615 (autoamplificado)) | PEG-L (JBL EON612 (autoamplificado)) | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | autoamplificado; XLR THRU en serie |
| senal | PEG-L (JBL EON612 (autoamplificado)) | LAT-L (JBL EON612 (autoamplificado)) | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | autoamplificado; XLR THRU en serie |
| senal | LAT-L (JBL EON612 (autoamplificado)) | EXT-L (JBL EON510 (autoamplificado)) | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | autoamplificado; XLR THRU en serie |
| senal | S32 (salidas) | MAIN-R (JBL EON615 (autoamplificado)) | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | autoamplificado |
| senal | MAIN-R (JBL EON615 (autoamplificado)) | PEG-R (JBL EON612 (autoamplificado)) | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | autoamplificado; XLR THRU en serie |
| senal | PEG-R (JBL EON612 (autoamplificado)) | LAT-R (JBL EON612 (autoamplificado)) | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | autoamplificado; XLR THRU en serie |
| senal | LAT-R (JBL EON612 (autoamplificado)) | EXT-R (JBL EON510 (autoamplificado)) | Cable microfono XLR3-XLR3 balanceado | XLR 3 polos | XLR 3 polos | 10 | 1 | autoamplificado; XLR THRU en serie |
| senal | AMP-SUB | SUB-L (Wharfedale Pro Impact X18B (sub pasivo)) | Altavoz 2x2,5 mm2 con Speakon NL2 | Speakon NL2 | Speakon NL2 | 15 | 1 | 1 canal(es) |
| senal | AMP-SUB | SUB-R (Wharfedale Pro Impact X18B (sub pasivo)) | Altavoz 2x2,5 mm2 con Speakon NL2 | Speakon NL2 | Speakon NL2 | 15 | 1 | 1 canal(es) |
| senal | S32 (salidas) | Behringer HA8000 | Cable linea TRS-XLR balanceado | Jack 6,3 mm TRS | XLR 3 polos | 10 | 8 | 8 mezcla(s) de retorno |
| senal | S32 (salidas) | 2 amplificadores individuales | Cable linea TRS-XLR balanceado | Jack 6,3 mm TRS | XLR 3 polos | 10 | 2 | 1 mezcla por amplificador |
| red | X32 (FOH) | X32 Compact (transmision en vivo) | CAT5e RJ45 | RJ45 (Ethernet) | RJ45 (Ethernet) | 5 | 1 | AES50 B de la FOH a la Compact (2 m en diagonal + holgura); longitud provisional |
| red | S32 | SD8 (bateria) | CAT5e RJ45 | RJ45 (Ethernet) | RJ45 (Ethernet) | 10 | 1 | AES50 B de la S32 a AES50 A de la SD8; longitud provisional |
| potencia | Red electrica | UPS Forza (X32 FOH) | Alimentacion 3x1,5 mm2 Schuko-IEC | Schuko CEE 7/4 | IEC C13/C14 | 10 | 1 |  |
| potencia | UPS Forza (X32 FOH) | X32 (FOH) | Alimentacion 3x1,5 mm2 Schuko-IEC | Schuko CEE 7/4 | IEC C13/C14 | 2 | 1 |  |
| potencia | Red electrica | UPS Forza (S32 junto a los musicos) | Alimentacion 3x1,5 mm2 Schuko-IEC | Schuko CEE 7/4 | IEC C13/C14 | 10 | 1 |  |
| potencia | UPS Forza (S32 junto a los musicos) | S32 | Alimentacion 3x1,5 mm2 Schuko-IEC | Schuko CEE 7/4 | IEC C13/C14 | 2 | 1 |  |

## Pendientes por confirmar
- posiciones de cajas, escenario, pulpito, zona de musicos, stagebox, FOH y X32 Compact en la planta son ESTIMADAS (origen: pared del escenario, x de izquierda a derecha vista desde FOH); reemplazar por medidas reales en recinto.* y altavoces[].pos_m
- medidas exactas del local y del escenario, y posicion de cada caja y de cada fuente (hoy solo hay medidas aproximadas)
- supuestos de geometria a confirmar: escenario de 3 x 2 m al centro del lado de 32 m con solo el pulpito encima, musicos en el piso a la izquierda del escenario (separados), S32 junto a los musicos, EXT sobre la pared del escenario, X32 Compact a 2 m en diagonal de la FOH, y techo de 15 m al centro y 5 m en los extremos (pendiente lineal)
- retardo de las EON510 de los extremos: hoy comparten salida por THRU, ver aviso (se necesita salida propia del S32 con retardo y confirmar en la X32 que esa salida admite retardo)
- cantidad real de microfonos de percusion, bronces y vientos (hoy hay un canal por grupo)
- modelos exactos: PGA de bateria, diadema Shure, receptor Sennheiser, amplificador Crest, amplificadores individuales de auriculares, fuente de 18 V y UPS Forza
- senal que entrega la salida XLR 'loop thru' de las EON615/612 (la hoja oficial solo dice loop thru) y orden de la cadena por lado; la EON510 va al final y no necesita THRU
- alimentacion electrica: acometida, circuitos y reparto por UPS (incluye alimentar las cajas de los extremos a 16 m del escenario)
- longitudes reales de cable (S32 a FOH, subs, IEM, speakon, AES50, tramo hasta los extremos)
- soporte de cada microfono y posicion en la zona de musicos
