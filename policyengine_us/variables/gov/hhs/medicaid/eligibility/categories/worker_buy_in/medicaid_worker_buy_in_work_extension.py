from policyengine_us.model_api import *


class medicaid_worker_buy_in_work_extension(Variable):
    entity = Person
    value_type = bool
    label = "Approved coverage month after a qualifying work interruption"
    definition_period = MONTH
    documentation = (
        "Enter only months approved under the state job loss or leave rule, "
        "including required work connection and prior participation. For "
        "Indiana basic and medically improved MEDWorks members, report "
        "involuntary job loss or temporary medical leave with a timely "
        "request and quarterly verification. For programs with an elapsed-month limit, "
        "supply medicaid_worker_buy_in_work_extension_start_date to apply "
        "the time limit to the reported months. "
        "Pennsylvania also waives the premium during approved good cause. Report only the months meeting state evidence and return-to-work requirements."
    )
    reference = (
        # PDF pages 116-118
        "https://hhs.iowa.gov/media/4012/download#page=116",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://legislature.mi.gov/documents/2013-2014/publicact/pdf/2014-PA-0518.pdf#page=2",
        # PDF pages 190-192
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Mobile/BEM/BEM%20Mobile.pdf#page=190",
        "https://www.revisor.mn.gov/statutes/2026/cite/256B.057",
        "https://codes.findlaw.com/in/title-12-human-services/in-code-sect-12-15-41-6/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-9-5",
    )

    def formula(person, period, parameters):
        return False
