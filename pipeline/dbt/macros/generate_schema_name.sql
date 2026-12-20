{#
  Padrão do dbt: <dataset do target>_<schema do modelo>.
  Com BQ_DATASET=cortes, o staging vai para cortes_staging e os marts para cortes.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ target.schema }}_{{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
