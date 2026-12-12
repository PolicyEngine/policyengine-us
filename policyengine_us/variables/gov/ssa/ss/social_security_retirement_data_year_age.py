from policyengine_us.model_api import *


class social_security_retirement_data_year_age(Variable):
    value_type = float
    quantity_type = STOCK
    default_value = 0
    entity = Person
    definition_period = YEAR
    label = "Age in the data year of the stored Social Security retirement benefit"
    documentation = "The record's age in social_security_retirement_data_year. Zero means not supplied: the data-year projection then reads the record's age in the scoring year, since a projected-year file holds ages fixed. Supply it for a record that ages between its data year and the scoring year. A whole number, no higher than the age in the scoring year and no more than one year below that age minus the years between (equal to it in the data year itself)."
