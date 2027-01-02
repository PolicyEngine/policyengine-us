from policyengine_us.model_api import *


def wic_income_parts(spm_unit, period, parameters):
    """Annual countable income of each person, and of the unit as a whole.

    The second part holds sources reported for the whole SPM unit, such as
    TANF, which belong to no one person.
    """
    person = spm_unit.members
    p = parameters(period).gov.usda.wic.income
    sources = p.sources
    personal = [s for s in sources if person.entity.get_variable(s).entity.is_person]
    shared = [s for s in sources if s not in personal]
    capital_gains = max_(0, person("capital_gains", period))
    personal_income = add(person, period, personal) + capital_gains
    for source in p.business_sources:
        personal_income = personal_income + max_(person(source, period), 0)
    return personal_income, add(spm_unit, period, shared)
