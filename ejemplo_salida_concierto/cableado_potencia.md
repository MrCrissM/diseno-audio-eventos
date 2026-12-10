```mermaid
flowchart TB
    Acometida["Acometida"] -->|"potencia-5x6-cee32, 20 m"| Distribucion["Distribucion"]
    Distribucion["Distribucion"] -->|"potencia-3x2.5-schuko x2, 10 m"| AMP_MAIN["AMP-MAIN"]
    Distribucion["Distribucion"] -->|"potencia-3x2.5-schuko x2, 10 m"| AMP_SUB["AMP-SUB"]
    Distribucion["Distribucion"] -->|"potencia-3x2.5-schuko, 10 m"| AMP_MON["AMP-MON"]
    Distribucion["Distribucion"] -->|"potencia-3x1.5-schuko, 10 m"| Digico_SD9__FOH_["Digico SD9 (FOH)"]
    Distribucion["Distribucion"] -->|"potencia-3x1.5-schuko, 10 m"| Stagebox_32_16["Stagebox 32/16"]
```
