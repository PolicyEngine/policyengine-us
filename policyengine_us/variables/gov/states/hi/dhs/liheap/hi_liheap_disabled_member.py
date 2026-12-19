from policyengine_us.model_api import *


class hi_liheap_disabled_member(Variable):
    value_type = bool
    entity = Person
    label = "Disabled member under Hawaii LIHEAP"
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        # PDF pages 2, 8, 20
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/07/Policies-and-Procedures-2020.pdf#page=2",
        "https://humanservices.hawaii.gov/wp-content/uploads/2025/07/Model-Plan-Packet-2026.pdf#page=55",
        "https://humanservices.hawaii.gov/wp-content/uploads/2026/09/H-HEAP-Model-Plan-for-DHS-Website.pdf#page=58",
    )

    def formula(person, period, parameters):
        sources = parameters(
            period
        ).gov.states.hi.dhs.liheap.payment.disabled_member_sources
        # Flags count when true, and amounts when positive over the year.
        return np.logical_or.reduce(
            [add(person, period, [source]) > 0 for source in sources]
        )
