from policyengine_us.model_api import *


class la_ccap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Eligible for Louisiana CCAP"
    reference = (
        "https://www.doa.la.gov/media/043btqeh/28v165.docx",
        "https://doe.louisiana.gov/docs/default-source/academics/bulletin-139.pdf?Status=Master&sfvrsn=f94813df_2#page=22",
        "https://doe.louisiana.gov/docs/default-source/child-care-providers/b-1110-eligibility-factor--employment-and-training.pdf",
    )
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        has_eligible_child = add(spm_unit, period, ["la_ccap_eligible_child"]) > 0
        # LAC 28:CLXV.505: categorically eligible households skip the income
        # and activity tests of §509.
        categorical = spm_unit("la_ccap_categorically_eligible", period)
        income_eligible = spm_unit("la_ccap_income_eligible", period)
        activity_eligible = spm_unit("la_ccap_activity_eligible", period)
        # LAC 28:CLXV.509.A.5.a.ii and iv count job training and education
        # beside work. No entry gives their hours, so a family reports the
        # test as met. Procedure B-1110 has said so since October 1, 2020 at
        # the latest.
        if (period.start.year, period.start.month) >= (2020, 10):
            activity_eligible = activity_eligible | spm_unit(
                "meets_ccdf_activity_test", period.this_year
            )
        # LAC 28:CLXV.509.A.5.e waives the test for 90 days while a parent
        # seeks work or training. Core carries an earlier month's answer
        # forward, so only a month with an entry of its own counts.
        name = "la_ccap_certified_while_seeking_work"
        if (period.start.year, period.start.month) >= (2025, 4) and (
            has_input_for_period(spm_unit.simulation, name, period)
        ):
            activity_eligible = activity_eligible | spm_unit(name, period)
        # The $1,000,000 asset limit follows the federal CCDF standard
        # (CCDF State Plan §2.2.6) and is not waived for any pathway.
        asset_eligible = spm_unit("is_ccdf_asset_eligible", period.this_year)
        return (
            has_eligible_child
            & asset_eligible
            & (categorical | (income_eligible & activity_eligible))
        )
