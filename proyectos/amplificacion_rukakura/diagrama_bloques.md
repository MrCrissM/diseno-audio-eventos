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
