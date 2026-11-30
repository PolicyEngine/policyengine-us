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
        "must be Roth. PolicyEngine treats prior-year payroll wages as wages "
        "from the employer sponsoring the plan."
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
        prior_wages = person("payroll_tax_gross_wages", period.last_year)
        catch_up_eligible = person("k401_catch_up_limit", period) > 0
        roth_catch_up_required = catch_up_eligible & (
            prior_wages > p.catch_up.roth_catch_up_wage_threshold
        )
        traditional_desired = add(
            person,
            period,
            [
                "traditional_401k_contributions_desired",
                "traditional_403b_contributions_desired",
            ],
        )
        regular_limit = getattr(p.limit, "401k")
        pretax_scale = min_(scale, regular_limit / max_(traditional_desired, 1))
        return where(roth_catch_up_required, pretax_scale, scale)
