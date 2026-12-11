from policyengine_us.model_api import *


class pa_ui_weekly_payable(Variable):
    """Payment for one representative claimed week while the dependents' allowance is payable, under Pennsylvania Unemployment Compensation Law § 404(e)(3)-(4) (43 P.S. § 804(e)(3)-(4)).

    Section 404(e)(4)(ii) reduces weekly compensation "as determined by
    applications of subsections (a) through (e)", so after the earnings
    deduction and with the dependents' allowance, by the § 301.8 rate (3.2%
    in 2026), rounded down to a whole dollar. L&I: a claimant at the $605
    maximum receives $585. The allowance is paid only in a week with
    compensation.

    Its proviso keeps a claimant whose weekly benefit rate exceeds the rate
    just below one-half of the maximum from being reduced below that half,
    rounded down ($302 in 2026, § 404(e)(4)(iii)), "except through the
    combined application of this subclause and subsection (d)". Every whole
    dollar from $68 to $605 is a table rate, so the floor protects rates of
    $302 or more. The model applies it in weeks without an earnings
    deduction and not in weeks with one, where the deduction and the
    reduction together lower compensation.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=159",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=160",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/using-the-uc-system/claimant-faqs/weekly-benefit-rate-faqs.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance.wba
        rate = person("pa_ui_weekly_benefit_amount", period).astype(int)
        compensation = person("pa_ui_weekly_compensation", period).astype(int)
        allowance = person("pa_ui_dependent_allowance", period).astype(int)
        total = where(compensation > 0, compensation + allowance, 0)
        kept_share = 10_000 - int(round(p.solvency_reduction * 10_000))
        reduced = total * kept_share // 10_000
        floor_amount = int(np.floor(p.max_amount * p.solvency_reduction_floor_share))
        protected = (rate >= floor_amount) & (compensation == rate)
        return where(protected, max_(reduced, floor_amount), reduced)
