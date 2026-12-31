from policyengine_us.model_api import *


class ca_marin_general_relief_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible person for the Marin County General Relief based on the immigration status requirements"
    defined_for = "in_marin"
    reference = (
        # PDF pages 18-21 (Sections 4.4, 4.6 and 4.6.3).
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
        # Sections 4.6 and 4.6.3 give older dependents separate cases.
        # Section II.N of the earlier standards also recognizes applicants
        # claimed on another person's return. Each must qualify individually.
        year = period.this_year
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        # Before the revised standards the separate-case threshold
        # does not exist. Preserve the prior applicant test.
        if period.start < (2025, 7, 1):
            return qualified & head_or_spouse
        dependent = person("is_tax_unit_dependent", year)
        old_enough = person("age_in_month", period) >= p.eligibility.separate_case_age
        return qualified & (head_or_spouse | (dependent & old_enough))
