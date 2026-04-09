import streamlit as st
import pandas as pd
import calendar
from io import BytesIO
from openpyxl.styles import PatternFill
import random
import os

def main():
    st.title("Generador de Cronograma 6×2 / 4×2")

    # ── 1. Operadores 6×2 ──────────────────────────────────────────
    st.header("Grupo 6×2")
    operators_6x2_input = st.text_area("Operadores 6×2 (uno por línea):")
    operators_6x2 = [o.strip() for o in operators_6x2_input.splitlines() if o.strip()]

    # ── 2. Operadores 4×2 ──────────────────────────────────────────
    st.header("Grupo 4×2")
    operators_4x2_input = st.text_area("Operadores 4×2 (uno por línea):")
    operators_4x2 = [o.strip() for o in operators_4x2_input.splitlines() if o.strip()]

    all_operators = operators_6x2 + operators_4x2

    if not all_operators:
        st.warning("⚠️ Ingresá al menos un operador en algún grupo.")
        return

    # Detectar duplicados entre grupos
    duplicados = set(operators_6x2) & set(operators_4x2)
    if duplicados:
        st.error(f"⚠️ Estos operadores están en ambos grupos: {', '.join(duplicados)}")
        return

    # ── 3. Encargados ──────────────────────────────────────────────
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

    # ── 4. Francos / Vacaciones ────────────────────────────────────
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

    # ── 5. Parámetros de ciclos ────────────────────────────────────
    st.header("Parámetros de ciclos")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Ciclo 6×2**")
        cycle_labor_6 = st.number_input("Días de trabajo (6×2)", min_value=1, value=6)
        cycle_rest_6  = st.number_input("Días de descanso (6×2)", min_value=0, value=2)
    with col2:
        st.markdown("**Ciclo 4×2**")
        cycle_labor_4 = st.number_input("Días de trabajo (4×2)", min_value=1, value=4)
        cycle_rest_4  = st.number_input("Días de descanso (4×2)", min_value=0, value=2)

    cycle_len_6 = cycle_labor_6 + cycle_rest_6
    cycle_len_4 = cycle_labor_4 + cycle_rest_4

    # ── 6. Año y mes ───────────────────────────────────────────────
    st.header("Período")
    col3, col4 = st.columns(2)
    with col3:
        year  = st.number_input("Año",  min_value=2000, max_value=2100, value=2025)
    with col4:
        month = st.number_input("Mes",  min_value=1,    max_value=12,   value=7)
    days_mes = calendar.monthrange(year, month)[1]

    # ── 7. Validar: un solo encargado en V por día ─────────────────
    warnings = []
    for d in range(1, days_mes + 1):
        vacs = [e for e in encargados if dias_libres.get(e, {}).get(d) == 'V']
        if len(vacs) > 1:
            keep = vacs[0]
            for e in vacs[1:]:
                dias_libres[e].pop(d, None)
            warnings.append(f"⚠️ Día {d}: solo un encargado en vacación; mantiene {keep}.")

    # ── 8. Offsets iniciales ───────────────────────────────────────
    st.header("Offsets")
    col5, col6 = st.columns(2)
    with col5:
        offset_6 = st.number_input(f"Desfase inicial 6×2 (0–{cycle_len_6-1})", min_value=0, max_value=cycle_len_6-1, value=0)
    with col6:
        offset_4 = st.number_input(f"Desfase inicial 4×2 (0–{cycle_len_4-1})", min_value=0, max_value=cycle_len_4-1, value=0)

    # ── 9. Cargar offsets previos ──────────────────────────────────
    uploaded = st.file_uploader("Cargar offsets previos (CSV)", type=["csv"])
    offsets = {}
    if uploaded:
        df_off = pd.read_csv(uploaded)
        offsets = dict(zip(df_off['Operador'], df_off['Offset']))
        st.success("✅ Offsets cargados manualmente.")
    else:
        prev_file = f"offsets_{year}_{month-1:02d}.csv"
        if os.path.exists(prev_file):
            dfp = pd.read_csv(prev_file)
            offsets = dict(zip(dfp['Operador'], dfp['Offset']))
            st.success("✅ Offsets del mes anterior cargados automáticamente.")

    # ── 10. Construir cronograma ───────────────────────────────────
    ordered_ops = encargados + \
                  [op for op in operators_6x2 if op not in encargados] + \
                  [op for op in operators_4x2 if op not in encargados]

    schedule     = pd.DataFrame('', index=ordered_ops, columns=range(1, days_mes + 1))
    next_offsets = {}

    # Offsets equidistantes para encargados según su grupo
    enc_offsets = {}
    n_enc = len(encargados)
    if n_enc > 0:
        for i, e in enumerate(encargados):
            if e in operators_6x2:
                cl = cycle_len_6; base = offset_6
            else:
                cl = cycle_len_4; base = offset_4
            step = round(cl / n_enc)
            enc_offsets[e] = offsets.get(e, (base + i * step) % cl)

    def get_cycle(op):
        """Devuelve (labor, cycle_len) según el grupo del operador."""
        if op in operators_6x2:
            return cycle_labor_6, cycle_len_6
        return cycle_labor_4, cycle_len_4

    def get_base_offset(op, idx):
        if op in operators_6x2:
            return (offset_6 + idx) % cycle_len_6
        return (offset_4 + idx) % cycle_len_4

    for idx, op in enumerate(ordered_ops):
        labor, cl = get_cycle(op)
        off = enc_offsets.get(op, offsets.get(op, get_base_offset(op, idx)))
        next_offsets[op] = (off + days_mes) % cl
        for d in range(1, days_mes + 1):
            if dias_libres.get(op, {}).get(d):
                schedule.at[op, d] = dias_libres[op][d]
            else:
                schedule.at[op, d] = 'X' if (off + d - 1) % cl < labor else ''

    # ── 11. Asignación de sedes ────────────────────────────────────
    for d in schedule.columns:
        activos    = [op for op in ordered_ops if schedule.at[op, d] == 'X']
        enc_disp   = [e  for e  in encargados  if schedule.at[e,  d] == 'X']
        if len(enc_disp) < 2:
            warnings.append(f"⚠️ Día {d}: menos de 2 encargados disponibles.")
        random.shuffle(enc_disp)
        c_enc = enc_disp[0] if len(enc_disp) >= 1 else (encargados[0] if encargados else None)
        f_enc = enc_disp[1] if len(enc_disp) >= 2 else (encargados[1] if len(encargados) > 1 else c_enc)

        sede_c = [c_enc] if c_enc else []
        sede_f = [f_enc] if f_enc and f_enc != c_enc else []
        resto  = [op for op in activos if op not in {c_enc, f_enc}]
        random.shuffle(resto)
        for op in resto:
            if len(sede_c) < 6:
                sede_c.append(op)
            else:
                sede_f.append(op)

        for op in activos:
            schedule.at[op, d] = 'C' if op in sede_c else 'F'

        if len(sede_c) != 6:
            warnings.append(f"⚠️ Día {d}: Ciudadela no tiene exactamente 6 (tiene {len(sede_c)}).")
        if len(sede_f) < 6:
            warnings.append(f"⚠️ Día {d}: Floresta tiene menos de 6 (tiene {len(sede_f)}).")

    # ── 12. Exportar Excel ─────────────────────────────────────────
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        schedule.to_excel(writer, sheet_name='Cronograma')
        ws = writer.book['Cronograma']
        fills = {
            'C': PatternFill('solid', start_color='CCE5FF', end_color='CCE5FF'),  # azul
            'F': PatternFill('solid', start_color='CCFFCC', end_color='CCFFCC'),  # verde
            'V': PatternFill('solid', start_color='FFFF99', end_color='FFFF99'),  # amarillo
            'E': PatternFill('solid', start_color='FFCCE5', end_color='FFCCE5'),  # rosa encargados
        }
        for row in ws.iter_rows(min_row=2, max_row=1+len(schedule), min_col=2, max_col=1+days_mes):
            for cell in row:
                op  = ws.cell(row=cell.row, column=1).value
                val = cell.value
                if op in encargados:
                    cell.fill = fills['E']
                elif val in fills:
                    cell.fill = fills[val]

    st.download_button("📥 Descargar cronograma Excel",
                       data=output.getvalue(),
                       file_name=f"cronograma_{year}_{month:02d}.xlsx")

    # ── 13. Offsets para el mes siguiente ─────────────────────────
    st.subheader("Offsets para el mes siguiente")

    # Mostrar separado por grupo para mayor claridad
    df_next = pd.DataFrame([
        {"Operador": op, "Grupo": "6×2" if op in operators_6x2 else "4×2", "Offset": next_offsets[op]}
        for op in ordered_ops
    ])
    st.dataframe(df_next, use_container_width=True)

    csv_offsets = df_next[['Operador','Offset']].to_csv(index=False).encode()
    st.download_button("📥 Descargar Offsets",
                       data=csv_offsets,
                       file_name=f"offsets_{year}_{month:02d}.csv",
                       mime="text/csv")
    # Guardar localmente también
    df_next[['Operador','Offset']].to_csv(f"offsets_{year}_{month:02d}.csv", index=False)

    # ── 14. Advertencias ──────────────────────────────────────────
    if warnings:
        st.subheader("⚠️ Advertencias")
        for w in warnings:
            st.warning(w)

if __name__ == '__main__':
    main()