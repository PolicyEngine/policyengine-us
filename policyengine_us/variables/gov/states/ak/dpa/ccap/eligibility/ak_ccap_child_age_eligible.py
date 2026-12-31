from policyengine_us.model_api import *


class ak_ccap_child_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Age eligible for Alaska CCAP"
    documentation = "Age eligibility at determination for the modeled Alaska CCAP pathways under 7 AAC 41.350(a)(1)."
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = (
        "https://aws.state.ak.us/OnlinePublicNotices/Notices/Attachment.aspx?id=164625#page=10",
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=910",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=173",
    )

    def formula(person, period, parameters):
        # This models PASS II/III under 7 AAC 41, with the under-13 limit
        # in 7 AAC 41.350(a)(1) and manual 4070-2. Court status alone does not
        # extend this limit. PASS I (TANF, 7 AAC 45) and PASS IV protective
        # care are separate pathways, not established by this age test.
        p = parameters(period).gov.states.ak.dpa.ccap.age_threshold
        age = person("age", period.this_year)
        return age < p.child

    def formula_2026_12_01(person, period, parameters):
        # 7 AAC 41.350(a)(1) also permits minors with a developmental disability.
        p = parameters(period).gov.states.ak.dpa.ccap.age_threshold
        age = person("age", period.this_year)
        # Candidate: us-ak:ccap-developmental-disability-verification
        has_developmental_disability = person(
            "ak_ccap_has_developmental_disability", period
        )
        return (age < p.child) | (
            has_developmental_disability & (age < p.child_with_developmental_disability)
        )
