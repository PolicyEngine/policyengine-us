from policyengine_us.model_api import *


class fcc_fpg_ratio(Variable):
    value_type = float
    entity = SPMUnit
    label = "Federal poverty ratio per FCC"
    documentation = (
        "SPM unit's ratio of all members' gross income to its federal poverty guideline"
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/CFR-2022-title47-vol3/pdf/CFR-2022-title47-vol3-sec54-400.pdf"
    unit = "/1"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        supplied = has_input_for_period(spm_unit.simulation, "irs_gross_income", period)
        income = person("irs_gross_income", period)
        if not supplied:
            dependent = person("is_tax_unit_dependent", period)
            if dependent.any():
                # IRS gross income masks dependents for the filer's return.
                # Use their tax income sources and their own taxable Social Security.
                dependent_income = 0
                for source in parameters(period).gov.irs.gross_income.sources:
                    if source == "taxable_social_security":
                        source = "dependent_taxable_social_security"
                    dependent_income += max_(0, add(person, period, [source]))
                income = where(dependent, dependent_income, income)
        return spm_unit.sum(income) / spm_unit("spm_unit_fpg", period)
