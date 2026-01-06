
# Simulation Configuration Constants

SEARCH_KEYS = [
    'Negative particle radius [m]', 
    'Positive particle radius [m]', 
    'Negative electrode thickness [m]', 
    'Positive electrode thickness [m]', 
    'Negative electrode porosity', 
    'Positive electrode porosity', 
    'Negative electrode Bruggeman coefficient (electrolyte)', 
    'Positive electrode Bruggeman coefficient (electrolyte)', 
    'Separator thickness [m]',
    'SEI resistivity [Ohm.m]',
    'SEI kinetic rate constant [m.s-1]', 
    'SEI open-circuit potential [V]',
    'SEI reaction exchange current density [A.m-2]',
    'SEI solvent diffusivity [m2.s-1]'
]

DEFAULT_MODEL_OPTIONS = {
    "SEI": "reaction limited",
    "SEI film resistance": "distributed",
}

# Experiment Defaults
DEFAULT_PARAM_SET = "Chen2020"
DEFAULT_MODEL_TYPE = "SPMe"
