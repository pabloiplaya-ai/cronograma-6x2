import streamlit as st
import pandas as pd
import calendar
from io import BytesIO
from openpyxl.styles import PatternFill
import os

def main():
    st.title("Generador de Cronograma 6×2 / 4×1")

    # 1. Operadores y Encargados
    st.header("Grupo 6×2")
    operators_6x2_input = st.text_area("Operadores 6×2 (uno por línea):")
    operators_6x2 = [o.strip() for o in operators_6x2_input.splitlines() if o.strip()]

    st.header("Grupo 4×1")
    operators_4x1_input = st.text_area("Operadores 4×1 (uno por línea):")
    operators_4x1 = [o.strip() for o in operators_4x1_input.splitlines() if o.strip()]

    all_operators = operators_6x2 + operators_4x1

    if not all_operators:
        st.warning("⚠️ Ingresá al menos un operador en algún grupo.")
        return

    duplicados = set(operators_6x2) & set(operators_4x1)
    if duplicados:
        st.error(f"⚠️ Estos operadores están en ambos grupos: {', '.join(duplicados)}")
        return

    st.header("Encargados")
    encargados_input = st.text_area("Encargados (uno por línea, deben estar en algún grupo):")
    encargados = [e.strip() for e in encargados_input.splitlines() if e.strip()]
    if not encargados:
        st.warning("⚠️ Ingresá al menos un encargado.")
        return
    missing = [e for e in encargados if e not in all_operators]
    if missing:
        st.error("Los siguientes encargados no están en ningún grupo:\n- " + "\n- ".join(missing))
        return

    # 2. Francos / Vacaciones
    st.markdown("**Opcional:** Francos o vacaciones — formato: operador,día[,V]")
    dias_libres_raw = st.text_area("Días libres/vacaciones (uno por línea, ej: Juan,15 o María,22,V)")
    dias_libres = {}
    for linea in dias_libres_raw.splitlines():
        parts = [p.strip() for p in linea.split(',')]
        if len(parts) >= 2:
            nombre = parts[0]
            try:
                dia = int(parts[1])
            except:
                continue
            marca = 'V' if len(parts) == 3 and parts[2].upper() == 'V' else 'F'
            if nombre in all_operators:
                dias_libres.setdefault(nombre, {})[dia] = marca

    # 3. Parámetros de ciclos (fijos según grupo)
    st.header("Parámetros de ciclos")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Ciclo 6×2**")
        cycle_labor_6 = st.number_input("Días de trabajo (6×2)", min_value=1, value=6)
        cycle_rest_6  = st.number_input("Días de descanso (6×2)", min_value=0, value=2)
    with col2:
        st.markdown("**Ciclo 4×1**")
        cycle_labor_4 = st.number_input("Días de trabajo (4×1)", min_value=1, value=4)
        cycle_rest_4  = st.number_input("Días de descanso (4×1)", min_value=0, value=1)

    cycle_len_6 = cycle_labor_6 + cycle_rest_6
    cycle_len_4 = cycle_labor_4 + cycle_rest_4

    # La rotación de sede es igual a los días de trabajo de cada grupo
    sede_rot_6 = cycle_labor_6   # 6 días trabajados → cambia sede
    sede_rot_4 = cycle_labor_4   # 4 días trabajados → cambia sede

    # 4. Año y mes
    st.header("Período")
    col3, col4 = st.columns(2)
    with col3:
        year  = st.number_input("Año",  min_value=2000, max_value=2100, value=2025)
    with col4:
        month = st.number_input("Mes",  min_value=1,    max_value=12,   value=7)
    days_mes = calendar.monthrange(year, month)[1]

    # 5. Validar un solo encargado en V por día
    warnings = []
    for d in range(1, days_mes + 1):
        vacs = [e for e in encargados if dias_libres.get(e, {}).get(d) == 'V']
        if len(vacs) > 1:
            keep = vacs[0]
            for e in vacs[1:]:
                dias_libres[e].pop(d, None)
            warnings.append(f"⚠️ Día {d}: solo un encargado en vacación; mantiene {keep}, quita {', '.join(vacs[1:])}.")

    # 6. Offsets iniciales
    st.header("Offsets")
    col5, col6 = st.columns(2)
    with col5:
        offset_6 = st.number_input(f"Desfase inicial 6×2 (0–{cycle_len_6-1})", min_value=0, max_value=cycle_len_6-1, value=0)
    with col6:
        offset_4 = st.number_input(f"Desfase inicial 4×1 (0–{cycle_len_4-1})", min_value=0, max_value=cycle_len_4-1, value=0)

    # 7. Cargar offsets previos
    st.markdown("**Opcional:** Subir CSV de offsets previos")
    uploaded = st.file_uploader("Cargar offsets (CSV)", type=["csv"])
    offsets      = {}   # offset de ciclo de trabajo
    sede_offsets = {}   # días ya trabajados en sede actual al inicio del mes
    sede_inicial = {}   # sede actual al inicio del mes ('C' o 'F')

    if uploaded:
        df_off = pd.read_csv(uploaded)
        offsets = dict(zip(df_off['Operador'], df_off['Offset']))
        if 'SedeOffset' in df_off.columns:
            sede_offsets = dict(zip(df_off['Operador'], df_off['SedeOffset']))
        if 'SedeActual' in df_off.columns:
            sede_inicial = dict(zip(df_off['Operador'], df_off['SedeActual']))
        st.success("✅ Offsets cargados manualmente.")
    else:
        prev_file = f"offsets_{year}_{month-1:02d}.csv"
        if os.path.exists(prev_file):
            dfp = pd.read_csv(prev_file)
            offsets = dict(zip(dfp['Operador'], dfp['Offset']))
            if 'SedeOffset' in dfp.columns:
                sede_offsets = dict(zip(dfp['Operador'], dfp['SedeOffset']))
            if 'SedeActual' in dfp.columns:
                sede_inicial = dict(zip(dfp['Operador'], dfp['SedeActual']))
            st.success("✅ Offsets del mes anterior cargados automáticamente.")

    # 8. Preparar orden de operadores
    ordered_ops = (encargados +
                   [op for op in operators_6x2 if op not in encargados] +
                   [op for op in operators_4x1 if op not in encargados])

    # 9. Funciones auxiliares
    def get_cycle(op):
        return (cycle_labor_6, cycle_len_6) if op in operators_6x2 else (cycle_labor_4, cycle_len_4)

    def get_sede_rot(op):
        return sede_rot_6 if op in operators_6x2 else sede_rot_4

    def get_base_offset(op, idx):
        return (offset_6 + idx) % cycle_len_6 if op in operators_6x2 else (offset_4 + idx) % cycle_len_4

    # 10. Offsets equidistantes para encargados
    enc_offsets = {}
    n_enc = len(encargados)
    if n_enc > 0:
        for i, e in enumerate(encargados):
            labor, cl = get_cycle(e)
            step = round(cl / n_enc)
            base = offset_6 if e in operators_6x2 else offset_4
            enc_offsets[e] = offsets.get(e, (base + i * step) % cl)

    # 11. Generar plan de trabajo (X / '' / F / V)
    work_plan     = {}
    cycle_offsets = {}
    next_offsets  = {}
    for idx, op in enumerate(ordered_ops):
        labor, cl = get_cycle(op)
        off = enc_offsets.get(op, offsets.get(op, get_base_offset(op, idx)))
        cycle_offsets[op] = off
        next_offsets[op]  = (off + days_mes) % cl
        plan = []
        for d in range(1, days_mes + 1):
            if dias_libres.get(op, {}).get(d):
                plan.append(dias_libres[op][d])
            else:
                plan.append('X' if (off + d - 1) % cl < labor else '')
        work_plan[op] = plan

    # 12. Inicializar estado de sede
    # sede_trabajados: cuántos días trabajados lleva en la sede actual (viene del mes anterior)
    # sede_actual: 'C' o 'F' (viene del mes anterior via CSV)
    sede_trabajados = {}
    sede_actual     = {}
    for i, op in enumerate(ordered_ops):
        sw = int(sede_offsets.get(op, 0))
        sede_trabajados[op] = sw
        if op in sede_inicial:
            sede_actual[op] = sede_inicial[op]
        else:
            # Primer mes: encargados escalonados, operadores todos en C
            if op in encargados:
                sede_actual[op] = 'C' if encargados.index(op) % 2 == 0 else 'F'
            else:
                sede_actual[op] = 'C'

    # 13. Asignar sedes día a día
    schedule = pd.DataFrame('', index=ordered_ops, columns=range(1, days_mes + 1))

    for d in range(1, days_mes + 1):
        idx_d = d - 1

        # Calcular asignación de sede para cada operador
        asignacion = {}
        for op in ordered_ops:
            val = work_plan[op][idx_d]
            if val in ('F', 'V', ''):
                asignacion[op] = val
            else:
                # Trabaja: asignar sede actual y avanzar contador
                asignacion[op] = sede_actual[op]
                sede_trabajados[op] += 1
                rot = get_sede_rot(op)
                if sede_trabajados[op] % rot == 0:
                    # Completó N días en esta sede → cambia
                    sede_actual[op] = 'F' if sede_actual[op] == 'C' else 'C'

        # 14. Ajustar para cumplir: exactamente 6 en C, ≥6 en F
        # con al menos 1 encargado en C
        en_c = [op for op in ordered_ops if asignacion[op] == 'C']
        en_f = [op for op in ordered_ops if asignacion[op] == 'F']

        # Garantizar exactamente 1 encargado en C
        enc_en_c = [e for e in encargados if asignacion[e] == 'C']
        enc_en_f = [e for e in encargados if asignacion[e] == 'F']

        # Si no hay ninguno en C, mover el primero de F a C
        if not enc_en_c and enc_en_f:
            mover = enc_en_f[0]
            asignacion[mover] = 'C'
            en_f.remove(mover)
            en_c.append(mover)
            enc_en_c = [mover]
            enc_en_f = enc_en_f[1:]

        # Si hay más de 1 encargado en C, los extras pasan a F
        if len(enc_en_c) > 1:
            for e in enc_en_c[1:]:
                asignacion[e] = 'F'
                en_c.remove(e)
                en_f.append(e)

        # Ajustar a exactamente 6 en C moviendo solo operadores no encargados
        ops_no_enc_c = [op for op in en_c if op not in encargados]
        ops_no_enc_f = [op for op in en_f if op not in encargados]

        while len(en_c) < 6 and ops_no_enc_f:
            mover = ops_no_enc_f.pop(0)
            asignacion[mover] = 'C'
            en_f.remove(mover)
            en_c.append(mover)

        while len(en_c) > 6 and ops_no_enc_c:
            mover = ops_no_enc_c.pop(0)
            asignacion[mover] = 'F'
            en_c.remove(mover)
            en_f.append(mover)

        # Escribir en schedule
        for op in ordered_ops:
            schedule.at[op, d] = asignacion[op]

        # Validaciones
        final_c = [op for op in ordered_ops if schedule.at[op, d] == 'C']
        final_f = [op for op in ordered_ops if schedule.at[op, d] == 'F']
        if len(final_c) != 6:
            warnings.append(f"⚠️ Día {d}: Ciudadela tiene {len(final_c)} (se esperan 6).")
        if len(final_f) < 6:
            warnings.append(f"⚠️ Día {d}: Floresta tiene {len(final_f)} (mínimo 6).")

    # 15. Exportar a Excel con colores
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        schedule.to_excel(writer, sheet_name='Cronograma')
        ws = writer.book['Cronograma']
        fills = {
            'C': PatternFill('solid', start_color='CCE5FF', end_color='CCE5FF'),
            'F': PatternFill('solid', start_color='CCFFCC', end_color='CCFFCC'),
            'V': PatternFill('solid', start_color='FFFF99', end_color='FFFF99'),
            'E': PatternFill('solid', start_color='FFCCE5', end_color='FFCCE5'),
        }
        for row in ws.iter_rows(min_row=2, max_row=1+len(schedule), min_col=2, max_col=1+days_mes):
            for cell in row:
                op  = ws.cell(row=cell.row, column=1).value
                val = cell.value
                if op in encargados:
                    cell.fill = fills['E']
                elif val in fills:
                    cell.fill = fills[val]

    st.download_button("📥 Descargar cronograma", data=output.getvalue(),
                       file_name=f"cronograma_{year}_{month:02d}.xlsx")

    # 16. Offsets para el mes siguiente
    st.subheader("Offset para mes siguiente")
    rows = []
    for op in ordered_ops:
        rot = get_sede_rot(op)
        rows.append({
            "Operador":   op,
            "Grupo":      "6×2" if op in operators_6x2 else "4×1",
            "Offset":     next_offsets[op],
            "SedeOffset": sede_trabajados[op] % rot,
            "SedeActual": sede_actual[op],
        })
    df_next = pd.DataFrame(rows)
    st.dataframe(df_next, use_container_width=True)

    csv_bytes = df_next[['Operador', 'Offset', 'SedeOffset', 'SedeActual']].to_csv(index=False).encode()
    df_next[['Operador', 'Offset', 'SedeOffset', 'SedeActual']].to_csv(
        f"offsets_{year}_{month:02d}.csv", index=False
    )
    st.download_button("📥 Descargar Offsets", data=csv_bytes,
                       file_name=f"offsets_{year}_{month:02d}.csv", mime="text/csv")

    # 17. Advertencias
    for w in warnings:
        st.warning(w)

if __name__ == '__main__':
    main()
