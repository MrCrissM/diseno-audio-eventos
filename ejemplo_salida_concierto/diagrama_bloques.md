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
