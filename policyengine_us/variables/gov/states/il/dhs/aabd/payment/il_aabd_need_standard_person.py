from policyengine_us.model_api import *


class il_aabd_need_standard_person(Variable):
    value_type = float
    entity = Person
    label = "Illinois Aid to the Aged, Blind or Disabled (AABD) need standard for each person"
    unit = USD
    definition_period = MONTH
    defined_for = "il_aabd_non_financial_eligible_person"
    reference = (
        "https://rockfordha.org/wp-content/uploads/2020/04/Public-Benefits-Quick-Reference-Guide-Updated.pdf#page=1",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.253",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.261",
    )

    def formula(person, period, parameters):
        needs = add(
            person,
            period,
            [
                "il_aabd_grant_amount",
                "il_aabd_utility_allowance_person",
                "il_aabd_personal_allowance",
                "il_aabd_shelter_allowance",
            ],
        )
        # 113.261: the home's allowances go on during a stay that a physician
        # certifies as temporary, for somebody without a spouse or dependent
        # child at home. 113.253(b): other residents get no grant adjustment.
        year = period.this_year
        spouse = person("ssi_co_resident_spouse_index", year) >= 0
        child = person("is_child", year) & person("is_tax_unit_dependent", year)
        parent = person("is_tax_unit_head_or_spouse", year)
        family = spouse | (parent & person.tax_unit.any(child))
        keeps_home = ~family & person(
            "ssi_temporary_institutionalization_applies", period
        )
        resident = person("il_aabd_long_term_care_resident", period)
        return where(
            resident & ~keeps_home,
            person("il_aabd_personal_allowance", period),
            needs,
        )
