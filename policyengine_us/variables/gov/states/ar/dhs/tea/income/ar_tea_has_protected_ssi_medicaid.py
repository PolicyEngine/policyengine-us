from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_us.model_api import *


class ar_tea_has_protected_ssi_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Arkansas TEA protected SSI-related Medicaid status"
    documentation = (
        "The person has a protected SSI-related Medicaid status under 20 CAR "
        "§ 502-506(a)(1). A supplied SSI Medicaid category without cash SSI in the year "
        "serves as a proxy. Supply this status directly when ordinary SSI receipt "
        "and protected Medicaid occur in different months of the year."
    )
    definition_period = MONTH
    reference = "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52668&subChapterID=230&subPartID=7993&titleID=20"
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        year = period.this_year
        simulation = person.simulation
        category_name = "medicaid_category"
        # Track new inputs even when no category has been supplied.
        simulation.get_holder(category_name)._record_store(year, next_sequence_number())
        # Calculating the Medicaid category can depend on TEA through taxable income.
        if not has_input_for_period(simulation, category_name, year):
            return person.filled_array(False)
        category = person(category_name, year)
        # Ordinary cash SSI in another month can also determine the annual category.
        cash_ssi_in_year = (person("ssi", year) > 0) | (
            add(person, year, ["receives_ssi"]) > 0
        )
        return (category == category.possible_values.SSI_RECIPIENT) & ~cash_ssi_in_year
