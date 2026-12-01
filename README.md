# Análisis de temperaturas desde CSV

Procesa tus mediciones localmente y genera gráficas de la derivada frente a la
temperatura, con barras de error y un ajuste lineal para cada serie. El proyecto se distribuye sin
datos ni gráficas precalculadas: tú añades tus archivos en tu ordenador.

## Instalación

Necesitas Python 3.10 o posterior. Desde la carpeta del proyecto, en PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Uso

1. Coloca los CSV dentro de `data/`. Los archivos de trabajo actuales son
   `one.csv` y `two.csv`; también puedes procesar cualquier otra cantidad.
2. Ejecuta desde la carpeta del proyecto:

   ```powershell
   .\.venv\Scripts\python.exe read_data.py
   ```

El programa busca todos los CSV de `data/`, muestra las filas procesadas y el
intercepto, la pendiente, `tau` y `T_eq` del ajuste principal de cada serie, además
de las pendientes extremas por el punto fijo, los tau derivados, `Tau_alt`,
`T_eq_min`, `T_eq_max` y `T_eq_alt ± delta_teq`.
Guarda un PNG junto a cada CSV con el
mismo nombre: `data/medidas.csv` produce `data/medidas.png`. Si ese PNG ya existe,
lo sobrescribe. Cada ejecución vuelve a leer los archivos disponibles; no vigila
la carpeta en segundo plano ni busca en subcarpetas.

También puedes procesar otra carpeta local:

```powershell
.\.venv\Scripts\python.exe read_data.py "C:\ruta\a\mis\mediciones"
```

Si no hay CSV, muestra un aviso. Si un archivo falla con alguno de los errores
controlados, informa del problema y continúa con los demás.

## Formato de los datos

La primera fila contiene los nombres de las columnas. La columna `Time` contiene
el tiempo en segundos; las columnas cuyo nombre empieza por `Temperature Run`
contienen las temperaturas en grados Celsius. Se admiten archivos UTF-8 con o
sin BOM. Las filas de datos deben contener números, sin una fila de unidades.

Usa tiempos numéricos con un intervalo constante y distinto de cero, comas como
separador y punto decimal. Las filas con tiempo o temperatura vacíos se omiten
para esa serie. Cada serie necesita al menos cuatro muestras y al menos dos
temperaturas interiores distintas para obtener un ajuste lineal. Evita valores
no finitos.

La derivada se calcula con las mediciones inmediatamente anterior y posterior:
`dT_dt[i] = (T[i+1] - T[i-1]) / (t[i+1] - t[i-1])`. El primer y el último
punto quedan fuera del ajuste. Se mantiene `fit = linregress(T, dT_dt)` como
ajuste principal: `dT/dt = m*T + b`, con `tau = -1/m` y `T_eq = -b/m`.

## Incertidumbre de la temperatura

Se adopta una incertidumbre de **±1 unidad de la última cifra registrada** en
cada temperatura. Si el dato tiene `d` decimales, `delta_T = 10**(-d) °C`.
Los datos actuales tienen dos decimales, por lo que su incertidumbre es
**±0.01 °C**: por ejemplo, `67.23 °C` se expresa como `(67.23 ± 0.01) °C`.
Con un decimal, la incertidumbre sería ±0.1 °C.

El programa obtiene la incertidumbre del texto original de cada medición,
conservando los ceros finales, y anuncia este criterio en consola. Las gráficas
muestran barras de error horizontales `±delta_T`, el ajuste principal, el punto
`(T_eq, 0)` y las rectas extremas.

## Propagación a tau con un punto fijo

El punto fijo es `(T_eq, 0)`, usando el `T_eq` del ajuste principal. Para cada
medición se consideran las rectas que pasan por ese punto y por cualquier punto
de su barra horizontal de temperatura. Cuando la barra no alcanza `T_eq`, los
extremos se encuentran en sus extremos:

```text
m_i± = dT_dt[i] / (T[i] ± delta_T[i] - T_eq)
```

Se aceptan únicamente **pendientes finitas y negativas**, que producen valores
de **tau finitos y positivos**. Las pendientes cero o positivas se descartan
del cálculo de los límites. También se excluyen las barras que toquen o crucen
`T_eq`, porque no permiten definir una pendiente extrema finita; su cantidad
se anuncia en consola. `m_min` y `m_max` se obtienen entre las barras restantes.
Todas las mediciones se conservan en el ajuste principal y en las gráficas.

```text
tau_from_m_min = -1 / m_min
tau_from_m_max = -1 / m_max
Tau_alt = (tau_from_m_min + tau_from_m_max) / 2
```

Esos dos valores son los límites inferior y superior de tau para las barras
aceptadas. Se imprime `Tau_alt ± delta_tau`, con
`delta_tau = (tau_from_m_max - tau_from_m_min) / 2`, como punto medio y
semianchura del intervalo.

Si no quedan candidatos válidos, el programa indica que `Tau_alt` no está
disponible y conserva los valores del ajuste principal, sin inventar límites.

Los valores de `tau` y `T_eq` del ajuste principal se conservan. El punto fijo
usa una **estimación de `T_eq` obtenida del ajuste**, no una medición independiente
conocida exactamente. Este método varía la temperatura dentro de sus barras y
mantiene fijos `dT/dt` y `T_eq`; no exige que las rectas extremas atraviesen todas
las barras simultáneamente.

## Límites de la temperatura de equilibrio a tau fijo

Para variar `T_eq` se mantiene fijo el **tau del ajuste principal** y se permite
variar el intercepto. Las rectas usadas para los límites de tau comparten
`(T_eq, 0)` y por tanto no pueden dar temperaturas de equilibrio diferentes.
Con tau fijo, cada extremo de cada barra de temperatura da:

```text
T_eq_i± = T[i] ± delta_T[i] + tau_fit * dT_dt[i]
T_eq_min = min(T_eq_i±)
T_eq_max = max(T_eq_i±)
T_eq_alt = (T_eq_max + T_eq_min) / 2
delta_teq = (T_eq_max - T_eq_min) / 2
```

El programa imprime `T_eq_alt ± delta_teq` junto al `T_eq` del ajuste principal.
Se incluyen todas las mediciones interiores: una temperatura negativa en Celsius
puede ser válida y no se descarta solo por su signo. Este intervalo geométrico
incluye la dispersión de los datos además de sus barras de error; mantiene fijos
tau y las derivadas. Los intervalos de tau y `T_eq` son cálculos separados, cada
uno condicionado al valor ajustado del otro parámetro, no un intervalo conjunto
de confianza.

## Archivos locales y Git

`data/` está reservada para archivos locales; Git solo incluye su marcador vacío
`.gitkeep`. Además, `.gitignore` excluye los CSV y PNG con extensiones `.csv`,
`.CSV`, `.png` y `.PNG` en todo el proyecto. No fuerces su inclusión con
`git add -f`. El programa no sube los datos a ningún servicio.

Estas reglas no eliminan archivos que ya estuvieran en commits anteriores.
