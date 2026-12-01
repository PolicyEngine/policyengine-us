from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_us.model_api import *


class ok_ssp_spouse_child_allocation(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma SSP ineligible spouse allocation for dependent children"
    definition_period = MONTH
    unit = USD
    reference = (
        # OAC 317:35-5-42(m)(2)(B) and (l)(2).
        "https://www.oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/eligibility-and-countable-income/countable-income-and-resources/determination-of-countable-income-for-individuals-categorically-.html",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-5",
        # OAC 340:15-1-2, as proposed in OKDHS circulation WF 22-15.
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-15%20Circulation.pdf#page=7",
    )
    documentation = (
        "The total allocation for the family's unmarried SSI-ineligible children "
        "who are not household heads and are younger than 18 (OAC 340:15-1-2). "
        "Each allocation is reduced by the child's own income. A child receiving "
        "public income-maintenance payments gets no allocation. A supplied "
        "monthly Oklahoma TANF payment for a child-only SPM unit establishes "
        "receipt for the children in that unit for that month."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.dhs.ssp
        child = person("ok_ssp_ineligible_child", period)
        receives_payment = person("ssi_receives_public_income_maintenance", period)
        # Use reported TANF payments to establish receipt. A unit with adults
        # and children does not identify which members are on the grant.
        simulation = person.simulation
        holder = simulation.get_holder("ok_tanf")
        # A branch can supply the first payment after this budget is cached.
        holder._record_store(period, next_sequence_number())
        if has_input_for_period(simulation, "ok_tanf", period):
            child_only = person.spm_unit.all(person("is_child", period.this_year))
            receives_payment = receives_payment | (
                child_only & (person.spm_unit("ok_tanf", period) > 0)
            )
        child = child & ~receives_payment
        child_income = max_(person("ssi_earned_income", period), 0) + max_(
            person("ssi_unearned_income", period), 0
        )
        allocation = child * max_(p.child_allocation - child_income, 0)
        return person.family.sum(allocation)
