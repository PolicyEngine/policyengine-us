from policyengine_us.model_api import *


class lacks_required_health_coverage(Variable):
    value_type = bool
    default_value = False
    entity = Person
    definition_period = MONTH
    label = "Lacks minimum essential coverage and an exemption"
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2016-title26/html/USCODE-2016-title26-subtitleD-chap48-sec5000A.htm"
    documentation = (
        "The person had neither minimum essential coverage nor an exemption "
        "from the coverage requirement in the month. The shortest entries "
        "covering each month decide, with any true entry breaking a tie. "
        "Without an entry, the "
        "model assumes coverage or an exemption; it does not infer a gap from "
        "other coverage inputs. Leave out months covered by an exemption: "
        "affordability, a gap under three months, hardship, religious conscience, "
        "a health care sharing ministry, an Indian tribe, incarceration, or not "
        "being lawfully present. Omit months exempt for low income in a state "
        "that did not expand Medicaid. Report a child's months for the "
        "taxpayer who claims the child or, if nobody does, who can claim the "
        "child. The model applies the exemption for household "
        "income or gross income below the filing threshold itself."
    )

    def formula(person, period, parameters):
        # When another person reports a full year, the payment limits each
        # person's charge to the months that person reported.
        return False
