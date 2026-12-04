from policyengine_us.model_api import *


class medicaid_ltss_community_spouse_refusal_exception(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS community spouse refusal or support-assignment exception"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Flags whether an institutionalized applicant with a community spouse "
        "satisfies one of the three federal 42 USC 1396r-5(c)(3) exceptions "
        "to counting community-spouse resources at initial eligibility: "
        "(A) the institutionalized spouse has assigned to the state any "
        "rights to support from the community spouse, (B) the "
        "institutionalized spouse lacks the ability to execute an assignment "
        "due to physical or mental impairment and the state has the right to "
        "bring a support proceeding against a community spouse without such "
        "assignment, or (C) the state determines that denial of eligibility "
        "would work an undue hardship (implemented in Ohio Admin. Code "
        "5160:1-6-04(E)(6), Oregon under 42 USC 1396r-5(c)(3), Ala. Admin. "
        "Code r. 560-X-25-.16(10)-(11), Georgia and Indiana under 42 USC "
        "1396r-5(c)(3), Idaho under 42 USC 1396r-5(c)(3) and approved "
        "SPA ID-21-0010, page 4, Arizona (A.A.C. R9-28-410(B)(3) and 42 "
        "USC 1396r-5(c)(3)), Tennessee (Tenn. Comp. R. & Regs. "
        "1200-13-20-.08(5)(l)1.(i)(II) and .08(5)(n)5.(ii), formerly (k) "
        "and (m), and independent federal support-assignment/incapacity "
        "under 42 USC 1396r-5(c)(3)), and New Mexico (42 USC "
        "1396r-5(c)(3))). When true at initial eligibility in those "
        "states, the protection is additive under 42 USC 1396r-5(c)(2)-(3): "
        "it preserves an ordinary CSRA pass and also passes an applicant "
        "whose own countable resources (or solely owned/titled resources "
        "in Ohio when oh_medicaid_ltss_solely_owned_countable_resources "
        "is supplied) meet the individual limit."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#c_3",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
        "https://www.medicaid.gov/Medicaid/spa/downloads/ID-21-0010.pdf#page=4",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-410",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
    )

    def formula(person, period, parameters):
        # Month-scope for IA, NV, and SC so prior-month inputs never carry
        # forward, while preserving legacy carry-forward and native branch
        # cache invalidation for earlier batches (such as OH) when period has
        # no explicit input.
        state = person.household("state_code", period)
        states = state.possible_values
        batch7_state = (
            (state == states.IA) | (state == states.NV) | (state == states.SC)
        )
        if np.all(batch7_state):
            return False
        if period.start.month > 1:
            prev_val = person(
                "medicaid_ltss_community_spouse_refusal_exception",
                period.offset(-1, MONTH),
            )
            return where(batch7_state, False, np.asarray(prev_val, dtype=bool))
        sim = getattr(person, "simulation", None)
        if sim is None:
            return False
        branch_name = getattr(sim, "branch_name", "default")
        holder = person.get_holder("medicaid_ltss_community_spouse_refusal_exception")
        if holder is None:
            return False
        cur_ord = (
            period.start.year * 10000 + period.start.month * 100 + period.start.day
        )
        prior_periods = sorted(
            [
                p_in
                for p_in in holder.get_input_periods(branch_name=branch_name)
                if (p_in.start.year * 10000 + p_in.start.month * 100 + p_in.start.day)
                < cur_ord
            ],
            key=lambda p_in: (
                p_in.start.year * 10000 + p_in.start.month * 100 + p_in.start.day
            ),
        )
        if not prior_periods:
            return False
        carried = person(
            "medicaid_ltss_community_spouse_refusal_exception", prior_periods[-1]
        )
        return where(batch7_state, False, np.asarray(carried, dtype=bool))
