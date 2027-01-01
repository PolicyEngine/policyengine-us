from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    counted_people,
    countable_income_with,
    spouse_in_unit,
    unearned_and_deemed_income,
)
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.income.ma_eaedc_standard_assistance import (
    one_person_standards,
)


class child_support_for_beneficiary(Variable):
    value_type = float
    entity = Person
    label = "Child support held by another person for this beneficiary"
    documentation = (
        "Annual amount included in a co-resident's child_support_received. "
        "Name the holder if ambiguous. Parent links alone never move money. "
        "Monthly payments use the same share as annual receipts."
    )
    unit = USD
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u"


class child_support_holder_id(Variable):
    value_type = int
    entity = Person
    label = "Person ID of the co-resident holding this beneficiary's support"
    documentation = "Enter on the beneficiary. Zero leaves the holder unspecified."
    definition_period = YEAR


class ma_eaedc_net_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC net income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-335",
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=56",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/Financial_Req/Inc_Deemed.htm",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        counted = counted_people(person, period)
        separate = person("ma_eaedc_separate_applicant", period)
        other_income = unearned_and_deemed_income(
            spm_unit, period, parameters, counted, separate
        )
        earned = spm_unit("ma_eaedc_countable_earned_income", period)
        return earned + other_income


class ma_eaedc_member_grant(Variable):
    value_type = float
    entity = Person
    label = "Grant paid to the person's Massachusetts EAEDC assistance unit"
    documentation = (
        "Separate applicants receive their own balances. Members of a joint "
        "unit share one grant, which must be counted only once as income."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/chapter-704-financial-eligibility/download"

    def formula(person, period, parameters):
        unit = person.spm_unit
        paid = unit("ma_eaedc", period)
        member = counted_people(person, period)
        separate = person("ma_eaedc_separate_applicant", period)
        multiple = separate & (unit.sum(separate) > 1) & (paid > 0)
        grant = where(member, paid, 0)
        if not np.any(multiple):
            return grant

        # 704.335 and 704.435: only a nonapplying spouse deems income.
        spouse = spouse_in_unit(person, period)
        both = (spouse >= 0) & separate[max_(spouse, 0)]
        alone, together = one_person_standards(person, period, parameters)
        standard = where(both, together, alone)
        nobody_else = np.zeros(person.count, dtype=bool)
        own = countable_income_with(person, period, parameters, nobody_else)
        deemed = person("ma_eaedc_deemed_spouse_income", period)
        income = own + where(both, 0, deemed)
        cents = np.rint(standard * 100) - np.rint(income * 100)
        own_grant = where(multiple, max_(cents, 0) / 100, 0)
        modeled_total = unit.sum(own_grant)
        # Keep exact modeled shares when they account for the payment.
        # Otherwise use the balances as weights, or split a payment equally
        # when no applicant has a positive balance.
        matches = np.rint(modeled_total * 100) == np.rint(paid * 100)
        positive = modeled_total > 0
        allocated = where(
            positive,
            own_grant * paid / where(positive, modeled_total, 1),
            paid / max_(unit.sum(separate), 1),
        )
        return where(multiple, where(matches, own_grant, allocated), grant)
