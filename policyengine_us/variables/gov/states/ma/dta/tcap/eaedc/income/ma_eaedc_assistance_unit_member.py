from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    adults_who_care_for,
    countable_income_with,
    lowest_in_unit,
    spouse_in_unit,
    ward_siblings,
)


class ma_eaedc_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Massachusetts EAEDC assistance unit"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "Reported membership overrides inference. Treat two "
        "qualifying spouses as one unit. Include one caretaker, "
        "unrelated dependent children and siblings identified by parent IDs. "
        "A caretaker or a carer is an adult head or spouse of the tax unit of "
        "the person they care for. When there are several, take the one who "
        "gives the unit the lowest countable income. "
        "When a child qualifies for TAFDC, the model pays one program for "
        "the household and omits a possible separate EAEDC grant for wards. "
        "Without an identifiable category, keep the SPM unit for the income test."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-700",
    )

    def formula(person, period, parameters):
        unit = person.spm_unit
        report = person("ma_eaedc_reported_assistance_unit_membership", period)
        candidate = report != report.possible_values.EXCLUDED
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
        age = person("age_in_month", period)
        head = person("is_tax_unit_head_or_spouse", period.this_year)
        disabled = person("is_disabled", period.this_year)
        ssi = person("is_ssi_eligible", period)
        individual = candidate & head & ~ssi & ((age >= p.elderly) | disabled)
        # Use entity IDs so reordering the people does not select another adult.
        order = np.asarray(person.ids)
        applicant = person.get_rank(unit, order, individual) == 0
        # Pending clarification of 704.310(A), keep jointly qualifying
        # spouses in one unit. The income formula counts each member once.
        spouse = spouse_in_unit(person, period)
        applicant = applicant | (
            individual & (spouse >= 0) & applicant[max_(spouse, 0)]
        )

        ward = person("ma_eaedc_eligible_dependent", period)
        custody = person("ma_eaedc_caretaker_custody_eligible", period)
        # Verification applies to every ward, including those who opt out.
        verified = unit.any(ward) & ~unit.any(ward & ~custody)
        # An explicit EAEDC dependent input identifies an unrelated child
        # even when the relationship input is left at its default.
        tafdc_child = ~ward & person("ma_tafdc_eligible_dependent", period.this_year)
        children = (ward | ward_siblings(person, period, ward)) & ~ssi & ~tafdc_child

        def lowest_income_adult(adult, others):
            # Any one of them may apply. A spouse who does not deems income.
            income = countable_income_with(person, period, parameters, others)
            deemed = person("ma_eaedc_deemed_spouse_income", period)
            return lowest_in_unit(person, adult & candidate & ~ssi, income + deemed)

        # 703.700(A)(3), the caretaker lives with the child and has custody.
        caretaker = adults_who_care_for(person, period, parameters, ward)
        caretaker_applies = lowest_income_adult(caretaker, children) & ~unit.any(
            tafdc_child
        )
        # 703.620, the carer looks after the disabled person in the home.
        disabled_dependent = person("ma_eaedc_eligible_disabled_dependent", period)
        carer = lowest_income_adult(
            adults_who_care_for(person, period, parameters, disabled_dependent),
            np.zeros(person.count, dtype=bool),
        )
        # Determine the category before applying individual membership reports.
        inferred = np.select(
            [
                verified & unit.any(caretaker),
                unit.any(individual),
                unit.any(disabled_dependent),
            ],
            [children | caretaker_applies, applicant, carer],
            default=True,
        )
        return where(
            report == report.possible_values.UNSPECIFIED,
            inferred,
            report == report.possible_values.INCLUDED,
        )
