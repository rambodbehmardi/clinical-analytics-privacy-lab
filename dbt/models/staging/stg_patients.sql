select
    patient_id,
    centre_id,
    region,
    case
        when 2026 - birth_year < 18 then '0-17'
        when 2026 - birth_year < 40 then '18-39'
        when 2026 - birth_year < 65 then '40-64'
        else '65+'
    end as age_band,
    sex
from {{ source('raw', 'patients') }}
