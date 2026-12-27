from policyengine_us.model_api import *


class ca_marin_general_relief_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible person for the Marin County General Relief based on the immigration status requirements"
    defined_for = "in_marin"
    reference = (
        # PDF pages 18-19 (Sections 4.4 and 4.4.3).
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=18",
        "https://marin.granicus.com/DocumentViewer.php?file=marin_ce4ed1aaf509aaf7176c360d26f8f1c6.pdf#page=10",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.local.ca.marin.general_relief
        immigration_status = person("immigration_status", period.this_year)
        immigration_status_str = immigration_status.decode_to_str()
        # Approximate PRUCOL with the available statuses in the dated parameter.
        # The revised standards (Section 4.4.3) explicitly include DACA.
        qualified = np.isin(immigration_status_str, p.qualified_immigration_status)
        # Sections II.E and 4.4 tie the citizenship requirement to the General Relief
        # Applicant/Recipient, so only the head or spouse of the tax unit must
        # hold a qualifying status; a dependent's status does not make the unit
        # eligible.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        return qualified & head_or_spouse
