from policyengine_us.model_api import *


class traditional_elective_deferral_contribution_scale(Variable):
    value_type = float
    entity = Person
    label = "Traditional 401(k) and 403(b) elective deferral contribution scale"
    unit = "/1"
    definition_period = YEAR
    documentation = (
        "Applies the shared elective deferral scale, then caps combined "
        "pretax deferrals at the regular limit when catch-up contributions "
        "must be Roth. The 403(b) long-service allowance can increase "
        "the pretax limit for 403(b) contributions."
    )
    reference = (
        # SECURE 2.0 Act section 603(a), adding IRC section 414(v)(7).
        "https://www.govinfo.gov/content/pkg/PLAW-117publ328/pdf/PLAW-117publ328.pdf#page=933",
        "https://www.irs.gov/pub/irs-drop/n-23-62.pdf#page=6",
    )

    def formula(person, period, parameters):
        return person("elective_deferral_contribution_scale", period)

    def formula_2026(person, period, parameters):
        scale = person("elective_deferral_contribution_scale", period)
        p = parameters(period).gov.irs.gross_income.retirement_contributions
        prior_wages = person("retirement_plan_sponsor_prior_year_fica_wages", period)
        catch_up_eligible = person("k401_catch_up_limit", period) > 0
        relief_applies = person("roth_catch_up_multiemployer_relief_applies", period)
        roth_catch_up_required = (
            catch_up_eligible
            & (prior_wages > p.catch_up.roth_catch_up_wage_threshold)
            & ~relief_applies
        )

        desired_401k = max_(person("traditional_401k_contributions_desired", period), 0)
        desired_403b = max_(person("traditional_403b_contributions_desired", period), 0)
        regular_limit = getattr(p.limit, "401k")
        allowance = max_(person("k403b_long_service_catch_up_allowance", period), 0)
        combined_scale = (regular_limit + allowance) / max_(
            desired_401k + desired_403b, 1
        )
        scale_401k = regular_limit / max_(desired_401k, 1)
        pretax_scale = min_(scale, min_(combined_scale, scale_401k))
        return where(roth_catch_up_required, pretax_scale, scale)
