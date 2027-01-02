from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.marin.general_relief.eligibility.ca_marin_general_relief_separate_spouses import (
    monthly_income,
    savings,
)


class ca_marin_general_relief_payable_person(Variable):
    value_type = bool
    entity = Person
    label = "Adult applicant with months of Marin County General Relief left"
    definition_period = MONTH
    defined_for = "ca_marin_general_relief_eligible_person"
    reference = (
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=10",
        # PDF pages 18 and 21 (Sections 4.3 and 4.6.3).
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=18",
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=26",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.local.ca.marin.general_relief.eligibility
        year = period.this_year
        spm_unit = person.spm_unit
        # Section 1.5 allows six months of aid in a 12-month period. The months
        # don't need to be consecutive, and work-exempt months don't count.
        # Add the reported balance from before January and other counties
        # to the non-exempt months paid here since January.
        months_of_aid = person("ca_marin_general_relief_earlier_months_of_aid", period)
        for month in year.get_subperiods(MONTH)[: period.start.month - 1]:
            aided = person("ca_marin_general_relief_payable_person", month) & (
                spm_unit("ca_marin_general_relief", month) > 0
            )
            employable = ~person("ca_marin_general_relief_work_exempt", month)
            months_of_aid = months_of_aid + (aided & employable)
        work_exempt = person("ca_marin_general_relief_work_exempt", period)
        within_limit = work_exempt | (months_of_aid < p.limit.months_of_aid)
        # The unit's CAPI is left out when somebody without CAPI in their own
        # case applies. The aid is then for that case, not for one with CAPI.
        capi_left_out = (spm_unit("ca_capi", year) > 0) & (
            spm_unit("ca_marin_general_relief_countable_capi", year) == 0
        )
        case_has_capi = person("ca_marin_general_relief_case_capi", period) > 0
        # Section 4.3: each applicant must be 18 or older.
        adult = person("age_in_month", period) >= p.age_threshold
        payable = adult & within_limit & ~(capi_left_out & case_has_capi)
        # An award to one spouse must not use up the other's aid months.
        separate = spm_unit("ca_marin_general_relief_separate_spouses", period)
        if not separate.any():
            return payable
        single = parameters(period).gov.local.ca.marin.general_relief.amount.single
        qualifies = (
            (savings(person, year) <= p.limit.liquid_assets.single)
            & (
                round_to_cents(person("personal_property", year))
                <= p.limit.personal_property.single
            )
            & (monthly_income(person, year) < single)
        )
        return payable & (~separate | qualifies)
