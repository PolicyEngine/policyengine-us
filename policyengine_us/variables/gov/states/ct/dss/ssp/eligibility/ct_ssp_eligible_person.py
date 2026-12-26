from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.dss.ssp.eligibility._ssi_payable import (
    ssi_payable,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_gross_unearned_sources import (
    ssi_gross_unearned_sources,
)
from policyengine_us.variables.gov.states.ct.dss.ssp._whole_cents import (
    whole_cents,
)


class ct_ssp_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Connecticut State Supplement to the Aged, Blind or Disabled"
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_319mm.htm#sec_17b-600",
        "https://www.cga.ct.gov/current/pub/chap_319s.htm#sec_17b-106",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm3---technical-eligibility-requirements-procedural-eligibility-requirements/3030_05.doc",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm5---treatment-of-income-income-eligibility/5020_70.doc",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ct.html",
        "https://portal.ct.gov/dss/knowledge-base/articles/cash-assistance/state-supplement-cash-assistance",
    )

    def formula(person, period, parameters):
        categorically_eligible = person("ct_ssp_categorically_eligible", period)
        resource_eligible = person("ct_ssp_resource_eligible", period)
        income_eligible = person("ct_ssp_income_eligible", period)

        # § 17b-600 covers people who receive SSI and people who, "except for
        # income, would be eligible" for it. UPM 3030.05 B.1 asks the second
        # group for "some other source of countable income in excess of the SSI
        # amount for which the individual would qualify", or for that much
        # income deemed to them. Someone who could receive SSI but does not is
        # in neither group.
        # § 17b-106(b) requires payment to facility residents who receive
        # Medicaid and SSI. The manual's budget for facility residents (UPM
        # 5030.15 C.1) also counts other income, so both groups apply to them.
        # Compare whole cents, so storage error does not decide whether SSI is
        # payable. Half a cent of SSI goes up to a payable cent.
        receives_ssi = whole_cents(person("ssi", period)) > 0
        over_income_for_ssi = whole_cents(person("uncapped_ssi", period)) <= 0

        # Test each source by itself, so a loss in one source does not cancel
        # a payment from another. Test the totals too, for income entered
        # without its source. A spouse's income is not deemed to a facility
        # resident (UPM 5020.70 B.1, B.2.b), so it is not a source here.
        income = [
            *parameters(period).gov.ssa.ssi.income.sources.earned,
            *ssi_gross_unearned_sources(parameters, period),
            "ssi_earned_income",
            "ssi_gross_unearned_income",
        ]
        has_other_income = np.any(
            [person(source, period) > 0 for source in income], axis=0
        )
        arrangement = person("ct_ssp_living_arrangement", period)
        in_facility = arrangement == arrangement.possible_values.MEDICAID_FACILITY
        otherwise_eligible = (
            categorically_eligible & resource_eligible & income_eligible
        )

        spouse = _ssi_spouse_index(person, period.this_year)
        index = np.maximum(spouse, 0)
        payable = ssi_payable(person, period, parameters, index, ~over_income_for_ssi)
        # Keep the federal result for entered deemed income and monthly SSI
        # below half a cent. The annual check also catches split earnings.
        over_income_for_ssi = where(
            in_facility, over_income_for_ssi, over_income_for_ssi | ~payable
        )

        # UPM 5020.70 C.2 and C.4 deem the applied income of an eligible
        # spouse living at home after that spouse’s disregards.
        has_deemed_income = (
            (spouse >= 0)
            & ~in_facility[index]
            & otherwise_eligible[index]
            & (person("ct_ssp_countable_income", period)[index] > 0)
        )
        for source in (
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
            "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
        ):
            has_deemed_income |= person(source, period) > 0
        has_other_income |= ~in_facility & has_deemed_income
        return otherwise_eligible & (
            receives_ssi | (over_income_for_ssi & has_other_income)
        )
