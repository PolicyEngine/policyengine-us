from policyengine_core.parameters import get_parameter
from policyengine_us.model_api import *


class ssi_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "SSI unearned income before excluded sources"
    unit = USD
    definition_period = YEAR
    documentation = "Unearned income from the SSI sources, including the sources that SSI excludes: interest and dividends since July 2004. Programs that count those sources read this instead of ssi_unearned_income."
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1121",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(c)(22)",
    )

    def formula(person, period, parameters):
        excluded = parameters(period).gov.ssa.ssi.income.exclusions.unearned_sources
        # Add back only the excluded sources that ssi_unearned_income leaves
        # out, so a reform that returns one to SSI's sources counts it once.
        # The sources are read as Core reads them for ssi_unearned_income.
        system = person.simulation.tax_benefit_system
        counted = system.variables["ssi_unearned_income"].adds or []
        if isinstance(counted, str):
            counted = get_parameter(system.parameters, counted)(period.start)
        # The VA deduction leaves the other sources in the parameter list
        # intact. A reform can also list sources alongside that subtotal.
        if "ssi_unearned_income_after_va_exclusions" in counted:
            counted = [
                *counted,
                *parameters(period).gov.ssa.ssi.income.sources.unearned,
            ]
        add_back = [source for source in excluded if source not in counted]
        return add(person, period, ["ssi_unearned_income", *add_back])
