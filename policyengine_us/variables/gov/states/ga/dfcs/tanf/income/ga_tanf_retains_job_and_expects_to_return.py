from policyengine_us.model_api import *


class ga_tanf_retains_job_and_expects_to_return(Variable):
    value_type = bool
    entity = Person
    label = (
        "Georgia TANF workers' compensation recipient retains job and expects to return"
    )
    documentation = (
        "The recipient remains employed while recovering from the injury and "
        "expects to return to that job. Without this information, Georgia TANF "
        "treats workers' compensation as unearned income."
    )
    definition_period = MONTH
    reference = "https://pamms.dhs.ga.gov/dfcs/tanf/1530/"
    defined_for = StateCode.GA
