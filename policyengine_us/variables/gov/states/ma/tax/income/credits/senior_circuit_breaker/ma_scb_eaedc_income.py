from policyengine_us.model_api import *


class ma_scb_eaedc_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Massachusetts EAEDC cash assistance counted for the Senior Circuit Breaker"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section6"
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        applicant = person("ma_eaedc_individual_applicant", period)
        individual_grant = person.spm_unit.sum(applicant) == 1
        grant = person.spm_unit("ma_eaedc", period)
        filer = ~person("is_tax_unit_dependent", period)
        return tax_unit.sum(
            where(
                individual_grant,
                where(applicant & filer, grant, 0),
                grant / person.spm_unit.nb_persons(),
            )
        )
