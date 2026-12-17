from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    with_magi_roles,
)


def magi_additions(person, period, parameters):
    """Each member's additions, with the return's amounts shared by the filers.

    ``person`` comes from with_magi_roles.
    """
    filer = person("is_aca_filer", period)
    personal = 0
    joint = 0
    for name in parameters(period).gov.hhs.medicaid.income.modification:
        variable = person.entity.get_variable(name, check_existence=True)
        if not variable.entity.is_person:
            joint = joint + person.tax_unit(name, period)
            continue
        amount = person(name, period)
        if name == "dependent_tax_exempt_social_security":
            # A filer's untaxed benefits are in the return's addition. Count
            # an amount supplied for the filer only when the return has none.
            on_return = person.tax_unit(
                "tax_unit_social_security_for_taxability", period
            )
            supplied = has_input_for_period(
                person.simulation, "filer_tax_exempt_social_security", period
            )
            amount = where(filer & (supplied | (on_return != 0)), 0, amount)
        personal = personal + amount
    return personal + joint * filer_share(person, period, person.filled_array(0.0))


class medicaid_magi_person(Variable):
    value_type = float
    entity = Person
    label = "Person-level Medicaid MAGI"
    unit = USD
    documentation = (
        "Each person's MAGI-based income: their Medicaid AGI plus the MAGI "
        "additions. A person-level addition, such as tax-exempt interest, is "
        "the person's own. MAGI filers, including inferred spouses, share "
        "return additions equally and net their Social Security together. "
        "Dependents count only their own additions. A person's loss can "
        "offset another member's income before the household floor."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_14_G",
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",
        "https://www.law.cornell.edu/cfr/text/42/435.603#e",
    )

    def formula(person, period, parameters):
        person = with_magi_roles(person, period)
        agi = person("medicaid_adjusted_gross_income_person", period)
        return agi + magi_additions(person, period, parameters)
