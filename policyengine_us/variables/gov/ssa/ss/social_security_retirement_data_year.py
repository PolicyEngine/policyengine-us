from policyengine_us.model_api import *


class social_security_retirement_data_year(Variable):
    value_type = float
    quantity_type = STOCK
    default_value = 0
    entity = Person
    definition_period = YEAR
    label = "Data year of the stored Social Security retirement benefit"
    documentation = "The year of social_security_retirement_data_year_reported, the reported retirement benefit the data-year projection starts from. Zero means none. A pure input with no formula and no uprating: a file for any scoring year carries it unchanged. The projection never infers a data year. A whole number; core stores it as a 32-bit float, so a value within float rounding of a whole year reads as that year."
