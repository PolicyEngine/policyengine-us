from policyengine_us.model_api import *


class medicaid_enrolled_for_ssi_state_supplement(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid enrollment for SSI state supplement eligibility"
    definition_period = YEAR
    reference = (
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_5000.pdf#page=2",
        "https://www.in.gov/fssa/ddars/bba/provider-resources/residential-care-assistance-program/",
        "https://khap.kdhe.ks.gov/kfmam/policydocs/state%20supplemental%20payment%20program%20policy%20memo.pdf#page=2",
        "https://www.ecfr.gov/current/title-42/section-435.554",
    )
    documentation = (
        "Medicaid enrollment condition for SSI/aged/blind/disabled state "
        "supplement candidates that require Medicaid enrollment. "
        "Uses supplied enrollment or the supplied SNAP/TANF community "
        "engagement exclusion when available. Otherwise it calculates "
        "enrollment without the exclusion to avoid the dependency on SNAP. "
        "SSI-recipient Medicaid coverage and RCAP age, blindness, and "
        "disability exemptions do not rely on that exclusion. Other "
        "consumers must use medicaid_enrolled, which retains the exclusion."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.work_requirements
        if not p.applies:
            return person("medicaid_enrolled", period)

        simulation = person.simulation
        holder = simulation.get_holder("medicaid_enrolled")
        branch_name = simulation.branch_name
        if period in holder.get_input_periods(branch_name):
            return holder.get_array(period, branch_name)

        # A supplied exclusion breaks the dependency on SNAP, so use ordinary
        # enrollment whether or not it was calculated first.
        pass_through = "medicaid_community_engagement_pass_through_eligible"
        january = period.first_month
        if january in simulation.get_holder(pass_through).get_input_periods(
            branch_name
        ):
            return person("medicaid_enrolled", period)

        # SNAP counts these supplements as income. Calculate Medicaid without
        # the SNAP/TANF exclusion to avoid recursing into SNAP.
        branch_name = f"{simulation.branch_name}_ssi_state_supplement_medicaid_{period}"
        try:
            branch = get_override_branch(
                simulation,
                branch_name,
                period,
                {
                    pass_through: (january, np.zeros(person.count, dtype=bool)),
                },
            )
            return branch.calculate("medicaid_enrolled", period)
        finally:
            # A branch clones cached arrays; retaining it would duplicate a
            # substantial part of the full-population simulation in memory.
            simulation.branches.pop(branch_name, None)
