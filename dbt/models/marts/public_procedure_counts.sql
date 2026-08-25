{% set k_threshold = env_var('K_THRESHOLD', '5') | int %}

with grouped as (
    select
        d.centre_id,
        d.region,
        d.age_band,
        p.procedure_code,
        count(distinct p.patient_id) as patient_count,
        count(*) as procedure_count
    from {{ ref('stg_procedures') }} as p
    inner join {{ ref('stg_patients') }} as d
        on d.patient_id = p.patient_id
    group by 1, 2, 3, 4
)

select
    md5(concat_ws('|', centre_id, region, age_band, procedure_code)) as cell_key,
    centre_id,
    region,
    age_band,
    procedure_code,
    case when patient_count >= {{ k_threshold }} then patient_count end
        as released_patient_count,
    case when patient_count >= {{ k_threshold }} then procedure_count end
        as released_procedure_count,
    case when patient_count < {{ k_threshold }} then 1 else 0 end as suppressed,
    {{ k_threshold }}::integer as k_threshold
from grouped
