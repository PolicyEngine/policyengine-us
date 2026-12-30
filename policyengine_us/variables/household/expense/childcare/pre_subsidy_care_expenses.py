from policyengine_us.model_api import *


class pre_subsidy_care_expenses(Variable):
    value_type = float
    entity = Person
    label = "Pre-subsidy care expenses for a disabled adult dependent or spouse"
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u_less_food_and_energy"
    unit = USD
    reference = "https://uscode.house.gov/us/usc/t26/s21/#b-2"
    documentation = """
    Raw household input, not net of any subsidy. A future adult-care
    subsidy program's benefit formula should read this directly (mirroring
    how CCAP/CCDF programs read pre_subsidy_childcare_expenses); other
    consumers of this expense should read care_expenses instead.

    Georgia TANF counts an adult's bill only when is_incapable_of_self_care
    is true for that person. is_disabled alone is insufficient.
    """
