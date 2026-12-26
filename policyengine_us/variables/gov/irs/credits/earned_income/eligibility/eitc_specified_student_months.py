from policyengine_us.model_api import *


class eitc_specified_student_months(Variable):
    value_type = int
    entity = Person
    label = "Months as an eligible student for the 2021 EITC age rule"
    unit = "month"
    documentation = (
        "Calendar months of 2021 in which a person reported as a student was "
        "enrolled at least half time in a college program that leads to a "
        "degree, certificate or other recognized educational credential. Count "
        "a month with enrollment on only some of its days. Leave out the "
        "months in which the person was in elementary or secondary school at "
        "the same time, and enter 0 if that covers all of them. The default "
        "takes a reported student to have attended all year."
    )
    definition_period = YEAR
    default_value = 12
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf#page=150",
        "https://www.govinfo.gov/content/pkg/USCODE-2021-title26/pdf/USCODE-2021-title26-subtitleA-chap1-subchapA-partIV-subpartA-sec25A.pdf#page=1",
        "https://www.govinfo.gov/content/pkg/USCODE-2021-title20/pdf/USCODE-2021-title20-chap28-subchapIV-partG-sec1091.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/p596--2021.pdf#page=17",
    )
