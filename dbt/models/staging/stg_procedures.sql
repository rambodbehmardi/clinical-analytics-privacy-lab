select
    procedure_id,
    patient_id,
    centre_id,
    procedure_code,
    event_date
from {{ source('raw', 'procedures') }}
