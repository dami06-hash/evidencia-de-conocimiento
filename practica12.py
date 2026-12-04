import requests
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

# Configuración de la página
st.set_page_config(page_title="Dashboard Meteorológico", layout="wide")
st.title("Dashboard de Análisis Meteorológico - OpenWeatherMap")

# ==========================================
# FASE 3: VALIDACIÓN SEGURA DEL TOKEN
# ==========================================
try:
    api_key = st.secrets["mi_token"].strip()
    if not api_key or api_key == "AQUI_VA_TU_TOKEN":
        st.error("Error: El token en secrets está vacío o tiene el valor de ejemplo. Deteniendo ejecución.")
        st.stop()
except Exception:
    st.error("Error: No se encontró 'mi_token'. Configúralo en .streamlit/secrets.toml (local) o en Streamlit Cloud.")
    st.stop()

# ==========================================
# FASE 1 y 2: CONSUMO DE API CON CACHÉ (+200 REGISTROS)
# ==========================================
@st.cache_data(ttl=3600)
def obtener_datos_clima(token):
    # 6 ciudades x 40 mediciones (5 días cada 3 horas) = 240 registros (> 200 requeridos)
    ciudades = [
        "Querétaro,MX", "Ciudad de México,MX", "Monterrey,MX",
        "Guadalajara,MX", "Mérida,MX", "Tijuana,MX"
    ]
    registros = []

    for city in ciudades:
        url = f"https://api.openweathermap.org/data/2.5/forecast?q={city}&units=metric&appid={token}&lang=es"
        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code != 200:
                mensaje = resp.json().get("message", "Error desconocido")
                return None, f"Error de la API ({resp.status_code}): {mensaje}"

            datos = resp.json()
            nombre_ciudad = datos.get("city", {}).get("name", city.split(",")[0])
            
            for item in datos.get("list", []):
                registros.append({
                    "ciudad": nombre_ciudad,
                    "fecha_hora": pd.to_datetime(item.get("dt_txt")),
                    "temp": item.get("main", {}).get("temp"),
                    "humedad": item.get("main", {}).get("humidity"),
                    "presion": item.get("main", {}).get("pressure"),
                    "viento": item.get("wind", {}).get("speed")
                })
        except requests.exceptions.RequestException as e:
            return None, f"Error de conexión con la API: {e}"

    return pd.DataFrame(registros), None

df, error_api = obtener_datos_clima(api_key)

if error_api:
    st.error(error_api)
    st.stop()

if df is None or df.empty:
    st.error("La API no devolvió registros válidos.")
    st.stop()

# ==========================================
# LIMPIEZA DOCUMENTADA
# ==========================================
len_inicial = len(df)
df_clean = df.dropna().copy()
df_clean["fecha"] = df_clean["fecha_hora"].dt.date
len_final = len(df_clean)

# ==========================================
# CONTROLES INTERACTIVOS EN BARRA LATERAL (MÍNIMO 2)
# ==========================================
st.sidebar.header("Filtros de Análisis")

# Control 1: Selector de categoría (6 ciudades)
lista_ciudades = sorted(df_clean["ciudad"].unique().tolist())
ciudades_seleccionadas = st.sidebar.multiselect(
    "1. Seleccionar ciudades:",
    options=lista_ciudades,
    default=lista_ciudades
)

# Control 2: Rango de fechas
fecha_min = df_clean["fecha"].min()
fecha_max = df_clean["fecha"].max()
rango_fechas = st.sidebar.date_input(
    "2. Rango de fechas del pronóstico:",
    value=(fecha_min, fecha_max),
    min_value=fecha_min,
    max_value=fecha_max
)

# Validar que el usuario haya elegido ambas fechas del rango
if isinstance(rango_fechas, tuple) and len(rango_fechas) == 2:
    fecha_inicio, fecha_fin = rango_fechas
else:
    st.warning("Por favor selecciona una fecha de inicio y una fecha de fin en el calendario.")
    st.stop()

# Aplicar ambos filtros
df_filtrado = df_clean[
    (df_clean["ciudad"].isin(ciudades_seleccionadas)) &
    (df_clean["fecha"] >= fecha_inicio) &
    (df_clean["fecha"] <= fecha_fin)
].copy()

if df_filtrado.empty:
    st.warning("No hay datos disponibles para la combinación de ciudades y fechas elegidas. Ajusta los filtros.")
    st.stop()

# Resumen de limpieza y métricas en el dashboard
with st.expander("Ver informe de limpieza de datos"):
    st.write(f"**Registros iniciales:** {len_inicial} | **Registros utilizables tras limpieza:** {len_final} | **Registros filtrados visibles:** {len(df_filtrado)}")
    st.write("**Valores faltantes por columna:**")
    st.write(df.isnull().sum())

col1, col2, col3, col4 = st.columns(4)
col1.metric("Registros Analizados", len(df_filtrado))
col2.metric("Temperatura Media", f"{df_filtrado['temp'].mean():.1f} °C")
col3.metric("Humedad Media", f"{df_filtrado['humedad'].mean():.1f} %")
col4.metric("Viento Medio", f"{df_filtrado['viento'].mean():.1f} m/s")

st.divider()

# ==========================================
# LAS 4 GRÁFICAS (Paleta institucional y 4 tipos de pregunta)
# ==========================================
plt.rcParams['font.sans-serif'] = 'Arial'
plt.rcParams['axes.edgecolor'] = '#B9C3D1'
paleta_curso = ['#1C4C9A', '#E69F00', '#56B4E9', '#009E73', '#0072B2', '#B9C3D1']

g_col1, g_col2 = st.columns(2)

# 1. Distribución (Histograma)
with g_col1:
    fig1 = plt.figure(figsize=(8, 5))
    plt.hist(df_filtrado['temp'], bins=20, color='#1C4C9A', edgecolor='white')
    plt.title("La mayoría de los registros térmicos se concentran en rangos templados", fontsize=11, fontweight='bold', pad=15)
    plt.xlabel("Temperatura (°C)")
    plt.ylabel("Frecuencia (número de registros)")
    plt.grid(axis='y', linestyle='--', alpha=0.5, color='#B9C3D1')
    plt.tight_layout()
    st.pyplot(fig1)

# 2. Comparación (Barras horizontales por ciudad)
with g_col2:
    comp_ciudades = df_filtrado.groupby('ciudad')['temp'].mean().sort_values(ascending=True).reset_index()
    colores_barras = ['#B9C3D1'] * (len(comp_ciudades) - 1) + ['#1C4C9A']

    fig2 = plt.figure(figsize=(8, 5))
    plt.barh(comp_ciudades['ciudad'], comp_ciudades['temp'], color=colores_barras)
    plt.title(f"{comp_ciudades.iloc[-1]['ciudad']} registra la temperatura promedio más alta del periodo", fontsize=11, fontweight='bold', pad=15)
    plt.xlabel("Temperatura promedio (°C)")
    plt.ylabel("Ciudad")
    plt.grid(axis='x', linestyle='--', alpha=0.5, color='#B9C3D1')
    plt.tight_layout()
    st.pyplot(fig2)

g_col3, g_col4 = st.columns(2)

# 3. Relación (Dispersión Temperatura vs Humedad)
with g_col3:
    fig3 = plt.figure(figsize=(8, 5))
    plt.scatter(df_filtrado['temp'], df_filtrado['humedad'], color='#1C4C9A', alpha=0.6)
    plt.title("A mayor temperatura ambiental tiende a disminuir la humedad relativa", fontsize=11, fontweight='bold', pad=15)
    plt.xlabel("Temperatura (°C)")
    plt.ylabel("Humedad relativa (%)")
    plt.grid(True, linestyle='--', alpha=0.5, color='#B9C3D1')
    plt.tight_layout()
    st.pyplot(fig3)

# 4. Evolución (Serie de tiempo real con fecha_hora)
with g_col4:
    fig4 = plt.figure(figsize=(8, 5))
    for idx, ciudad in enumerate(ciudades_seleccionadas):
        datos_ciudad = df_filtrado[df_filtrado['ciudad'] == ciudad].sort_values('fecha_hora')
        color = paleta_curso[idx % len(paleta_curso)]
        plt.plot(datos_ciudad['fecha_hora'], datos_ciudad['temp'], label=ciudad, color=color, linewidth=2)

    plt.title("La temperatura oscila en ciclos diarios marcados de día y noche en todas las ciudades", fontsize=11, fontweight='bold', pad=15)
    plt.xlabel("Fecha y hora del pronóstico")
    plt.ylabel("Temperatura (°C)")
    plt.xticks(rotation=30)
    plt.legend(title="Ciudad", frameon=False, fontsize=8)
    plt.grid(True, linestyle='--', alpha=0.5, color='#B9C3D1')
    plt.tight_layout()
    st.pyplot(fig4)

st.divider()

# Tabla de datos
st.subheader("Datos Meteorológicos Procesados")
st.dataframe(df_filtrado.drop(columns=["fecha"]), width="stretch")