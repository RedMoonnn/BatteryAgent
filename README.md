# BatteryAgent

Overleaf: XXXX

## Related Work

- Good Survey:
  - [From AI for Science to Agentic Science: A Survey on Autonomous Scientific Discovery](XXXX)
  - [Deep Research: A Survey of Autonomous Research Agents](XXXX)

- LLM for Battery
  - [[Joule 2508] Large language models for batteries](XXXX(25)00218-1?_returnURL=https%3A%2F%2Flinkinghub.elsevier.com%2Fretrieve%2Fpii%2FS2542435125002181%3Fshowall%3Dtrue)

- LLM-Agent
  - [[ICLR 2025 Oral] AFlow: Automating Agentic Workflow Generation ](XXXX)
  - [[ICLR 2025 Poster] Agent S: An Open Agentic Framework that Uses Computers Like a Human](XXXX)
  - [[ICLR 2025 Reject] ControlAgent: Automating Control System Design via Novel Integration of LLM Agents and Domain Expertise](XXXX)

- LLM-Agent For Parameter
  - [[arXiv 2506] LLM Agent for Hyper-Parameter Optimization](XXXX)
  - [[arXiv 2505] LLM-DSE: Searching Accelerator Parameters with LLM Agents](XXXX)
  - [[arXiv 2402] Large Language Model Agent for Hyper-Parameter Optimization](XXXX)

- BO
  - [[NeurIPS 2024 spotlight] Principled Bayesian Optimization in Collaboration with Human Experts](XXXX)
  - [[ICLR 2024] Large Language Models to Enhance Bayesian Optimization](XXXX)
 
- Battery Simulation and Inverse Design
  - [Modeling and simulation of lithium-ion batteries from a systems engineering perspective](XXXX)
  - [An inverse method for estimating the electrochemical parameters of lithium-ion batteries](XXXX)
  - [Inverse parameter determination in the development of an optimized lithium iron phosphate–Graphite battery discharge model](XXXX)
    

## Generate Simulated Data

This section describes how to generate simulated data using the **DFN** model with configurable parameters.

---

### Single-Parameter Variations

- **Model:** `DFN`
- **Options:**
  ```python
  options = {
      "SEI": "reaction limited",       # Ensure SEI model is enabled
      "SEI film resistance": "distributed",
  }
  ```

- **Parameter sets (choose one):**
  - `Chen2020`
  - `ORegan2022`
  - `Prada2013`
  - `Ecker2015`
  - `Marquis2019`

- **Charge C-rates (choose one):**
  - `0.2C`, `1C`, `2C`

- **Discharge C-rates (choose one):**
  - `0.2C`, `1C`, `2C`

- **Parameter changes (relative to base values):**
  - `Negative particle radius [m]`: `base * 0.5`, `base * 2.0`
  - `Positive particle radius [m]`: `base * 0.5`, `base * 2.0`
  - `Negative electrode thickness [m]`: `base * 0.75`, `base * 1.5`
  - `Positive electrode thickness [m]`: `base * 0.75`, `base * 1.5`
  - `Negative electrode porosity`: `base - 0.05`, `base + 0.05`
  - `Positive electrode porosity`: `base - 0.05`, `base + 0.05`
  - `Negative electrode Bruggeman coefficient (electrolyte)`: `1.5`, `2.0`, `2.5`
  - `Positive electrode Bruggeman coefficient (electrolyte)`: `1.3`, `1.8`, `2.3`
  - `Separator thickness [m]`: `0.7`, `1.3`

####  Final Selection Process

After going through all the above options, we filtered out the ones that **failed the PyBaMM simulation**, resulting in **890 combinations**.  
Next, we filtered out the combinations that had a **capacity difference of less than 1%** from the default parameters, leaving **233 combinations**.  
Finally, we randomly extracted **100 combinations** from these 233, which are the ones used for the experiment.

Example:
```yaml
1:
  charge_c_rate: 0.2
  discharge_c_rate: 0.2
  model_name: DFN
  param_name: Chen2020
  parameter_change:
    Negative particle radius [m]: 1.172e-05
```

---

### Multi-Parameter Combinations

- **Model:** `DFN`
- **Options:**
  ```python
  options = {
      "SEI": "reaction limited",       # Ensure SEI model is enabled
      "SEI film resistance": "distributed",
  }
  ```

- **Parameter sets (choose one):**
  - `Chen2020`
  - `ORegan2022`
  - `Prada2013`
  - `Ecker2015`
  - `Marquis2019`

- **Charge C-rates (choose one):**
  - `0.2C`, `1C`, `2C`

- **Discharge C-rates (choose one):**
  - `0.2C`, `1C`, `2C`

- **Predefined parameter combinations:**
  ```python
  multi_combos = [
      # 1. Max-power, manufacturing-plausible
      dict("Negative particle radius [m]"=0.7, "Positive particle radius [m]"=0.7,
           "Negative electrode thickness [m]"=0.85, "Positive electrode thickness [m]"=0.9,
           "Negative electrode porosity"=+0.04, "Positive electrode porosity"=+0.04,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.5,
           "Positive electrode Bruggeman coefficient (electrolyte)"=1.5,
           "Separator thickness [m]"=0.9),

      # 2. Energy-leaning but realistic (maintain N/P ratio ~1.1)
      dict("Negative particle radius [m]"=1.0, "Positive particle radius [m]"=1.0,
           "Negative electrode thickness [m]"=1.10, "Positive electrode thickness [m]"=1.25,
           "Negative electrode porosity"=-0.02, "Positive electrode porosity"=-0.03,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Positive electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Separator thickness [m]"=1.0),

      # 3. Electrolyte-limited cathode (diagnostic)
      dict("Negative particle radius [m]"=1.0, "Positive particle radius [m]"=1.0,
           "Negative electrode thickness [m]"=1.0, "Positive electrode thickness [m]"=1.25,
           "Negative electrode porosity"=0, "Positive electrode porosity"=-0.05,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.6,
           "Positive electrode Bruggeman coefficient (electrolyte)"=2.0,
           "Separator thickness [m]"=1.2),

      # 4. Solid-diffusion-limited (both electrodes)
      dict("Negative particle radius [m]"=1.5, "Positive particle radius [m]"=1.5,
           "Negative electrode thickness [m]"=1.0, "Positive electrode thickness [m]"=1.0,
           "Negative electrode porosity"=0, "Positive electrode porosity"=0,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Positive electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Separator thickness [m]"=1.0),

      # 5. Anode-biased diffusion limit
      dict("Negative particle radius [m]"=1.8, "Positive particle radius [m]"=1.0,
           "Negative electrode thickness [m]"=1.15, "Positive electrode thickness [m]"=1.0,
           "Negative electrode porosity"=0, "Positive electrode porosity"=0,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Positive electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Separator thickness [m]"=1.0),

      # 6. Cathode-biased diffusion limit
      dict("Negative particle radius [m]"=1.0, "Positive particle radius [m]"=1.8,
           "Negative electrode thickness [m]"=1.0, "Positive electrode thickness [m]"=1.15,
           "Negative electrode porosity"=0, "Positive electrode porosity"=0,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Positive electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Separator thickness [m]"=1.0),

      # 7. High-ε / low-tortuosity (ionic-friendly)
      dict("Negative particle radius [m]"=1.0, "Positive particle radius [m]"=1.0,
           "Negative electrode thickness [m]"=1.10, "Positive electrode thickness [m]"=1.10,
           "Negative electrode porosity"=+0.06, "Positive electrode porosity"=+0.06,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.5,
           "Positive electrode Bruggeman coefficient (electrolyte)"=1.5,
           "Separator thickness [m]"=1.0),

      # 8. Low-ε / high-tortuosity (ionic bottleneck)
      dict("Negative particle radius [m]"=1.0, "Positive particle radius [m]"=1.0,
           "Negative electrode thickness [m]"=1.0, "Positive electrode thickness [m]"=1.0,
           "Negative electrode porosity"=-0.06, "Positive electrode porosity"=-0.06,
           "Negative electrode Bruggeman coefficient (electrolyte)"=2.0,
           "Positive electrode Bruggeman coefficient (electrolyte)"=2.0,
           "Separator thickness [m]"=1.2),

      # 9. Asymmetric particles (fast anode / slow cathode)
      dict("Negative particle radius [m]"=0.7, "Positive particle radius [m]"=1.4,
           "Negative electrode thickness [m]"=1.0, "Positive electrode thickness [m]"=1.1,
           "Negative electrode porosity"=0, "Positive electrode porosity"=0,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Positive electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Separator thickness [m]"=1.0),

      # 10. Asymmetric particles (slow anode / fast cathode)
      dict("Negative particle radius [m]"=1.4, "Positive particle radius [m]"=0.7,
           "Negative electrode thickness [m]"=1.1, "Positive electrode thickness [m]"=1.0,
           "Negative electrode porosity"=0, "Positive electrode porosity"=0,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Positive electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Separator thickness [m]"=1.0),

      # 11. Thin separator + thick electrodes (rate-assist)
      dict("Negative particle radius [m]"=1.0, "Positive particle radius [m]"=1.0,
           "Negative electrode thickness [m]"=1.20, "Positive electrode thickness [m]"=1.25,
           "Negative electrode porosity"=-0.02, "Positive electrode porosity"=-0.03,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Positive electrode Bruggeman coefficient (electrolyte)"=1.7,
           "Separator thickness [m]"=0.85),

      # 12. Thick separator + low-ε (ionic choke)
      dict("Negative particle radius [m]"=1.0, "Positive particle radius [m]"=1.0,
           "Negative electrode thickness [m]"=1.10, "Positive electrode thickness [m]"=1.10,
           "Negative electrode porosity"=-0.04, "Positive electrode porosity"=-0.04,
           "Negative electrode Bruggeman coefficient (electrolyte)"=1.9,
           "Positive electrode Bruggeman coefficient (electrolyte)"=1.9,
           "Separator thickness [m]"=1.5),
  ]
  ```

#### Final Selection Process

After going through all the above options, we filtered out the ones that **failed the PyBaMM simulation**, resulting in **534 combinations**.  
Next, we filtered out the combinations that had a **capacity difference of less than 1%** from the default parameters, leaving **373 combinations**.  
Finally, we randomly extracted **100 combinations** from these 373, which are the ones used for the experiment.

Example:
```yaml
1:
  charge_c_rate: 0.2
  discharge_c_rate: 0.2
  model_name: DFN
  param_name: Chen2020
  parameter_change:
    Negative electrode Bruggeman coefficient (electrolyte): 1.5
    Negative electrode porosity: 0.29
    Negative electrode thickness [m]: 7.242e-05
    Negative particle radius [m]: 4.102e-06
    Positive electrode Bruggeman coefficient (electrolyte): 1.5
    Positive electrode porosity: 0.375
    Positive electrode thickness [m]: 6.803999999999999e-05
    Positive particle radius [m]: 3.6539999999999997e-06
    Separator thickness [m]: 1.08e-05
```
---


### SEI-Parameter Variations
- **Model:** `DFN`
- **Options:**
  ```python
  options = {
      "SEI": "reaction limited",       # Ensure SEI model is enabled
      "SEI film resistance": "distributed",
  }
  ```

- **Parameter sets (choose one):**
  - `Chen2020`

- **Charge C-rates (choose one):**
  - `1C`

- **Discharge C-rates (choose one):**
  - `1C`

- **Predefined parameter combinations:**
```python
sei_combos = [
    # 1. Loss of Lithium Inventory (LLI) by continuous SEI growth
    {
        "overrides": {
            "SEI reaction exchange current density [A.m-2]": {"op": "mul", "value": 2.0},  # faster growth
        }
    },

    # 2. Impedance rise due to resistive SEI thickening
    {
        "overrides": {
            "SEI resistivity [Ohm.m]": {"op": "mul", "value": 5.0},  # thicker/more resistive film
        }
    },

    # 3. Calendar aging at rest (diffusion-limited SEI)
    {
        "overrides": {
            "Outer SEI solvent diffusivity [m2.s-1]": {"op": "mul", "value": 0.2},  # transport bottleneck
        }
    },

    # 4. Temperature-stressed calendar aging
    {
        "overrides": {
            "Cell temperature [K]": {"op": "set", "value": 318.15},  # 45 °C
            "SEI reaction exchange current density [A.m-2]": {"op": "mul", "value": 2},  # accelerated growth
        }
    },

    # 5. High-SOC accelerated aging (stronger driving force near top of charge)
    {
        "overrides": {
            "Inner SEI open-circuit potential [V]": {"op": "add", "value": -0.02},  # stronger driving force at high SOC
        }
    },
]

```