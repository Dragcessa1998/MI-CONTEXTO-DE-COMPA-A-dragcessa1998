# Cierre financiero de Nexova · 2026-11

Versión 1. Cada cifra se puede rastrear en el anexo.

## 1. Resumen ejecutivo

- Ingresos consolidados: 562.560 EUR, frente a 594.800 EUR presupuestados.
- Gastos consolidados registrados: 560.616,12 EUR, frente a 555.342 EUR comparables.
- Resultado provisional: 1.943,88 EUR.
- Desviaciones relevantes: Soporte externalizado, Formación corporativa, Plataforma de búsqueda (JobReach Pro), Telefonía de soporte (VoxCloud Contact).
- Datos faltantes: Viajes y desplazamientos; registros dudosos: 0.

## 2. Resultado consolidado en EUR

| Concepto | Presupuesto total | Presupuesto comparable | Real | Desviación |
|---|---:|---:|---:|---:|
| Ingresos | 594.800 EUR | 594.800 EUR | 562.560 EUR | −32.240 EUR |
| Gastos | 561.342 EUR | 555.342 EUR | 560.616,12 EUR | 5.274,12 EUR |
| Resultado | 33.458 EUR | 39.458 EUR | 1.943,88 EUR | −37.514,12 EUR |

El presupuesto comparable excluye las partidas sin datos reales. Tipo de cambio: 1 USD = 0,92 EUR.

## 3. Ingresos por línea de negocio

| Línea | Presupuesto | Real | Real en EUR | Desviación | Estado |
|---|---:|---:|---:|---:|---|
| Selección de talento | 300.000 EUR | 312.000 EUR | 312.000 EUR | +4 % |  |
| Soporte externalizado | 190.000 USD | 168.000 USD | 154.560 EUR | −11,6 % | Relevante |
| Formación corporativa | 120.000 EUR | 96.000 EUR | 96.000 EUR | −20 % | Relevante |

## 4. Gastos por país

### España (EUR)

| Partida | Presupuesto | Real | Desviación | Estado |
|---|---:|---:|---:|---|
| Plataforma de búsqueda (JobReach Pro) | 26.000 EUR | 28.080 EUR | +8 % | Relevante |
| Evaluación psicométrica (AssessPro) | 11.400 EUR | 11.856 EUR | +4 % |  |
| Salas de formación (Espacios Turia) | 5.040 EUR | 5.140,80 EUR | +2 % |  |
| Nómina | 380.000 EUR | 383.000 EUR | +0,8 % |  |
| Alquiler de oficinas | 18.000 EUR | 18.000 EUR | +0 % |  |
| Marketing | 12.000 EUR | 12.400 EUR | +3,3 % |  |
| Viajes y desplazamientos | 6.000 EUR | — | — | **Sin registros** |

### Estados Unidos (USD)

| Partida | Presupuesto | Real | Desviación | Estado |
|---|---:|---:|---:|---|
| Telefonía de soporte (VoxCloud Contact) | 2.850 USD | 3.021 USD | +6 % | Relevante |
| Nómina | 95.000 USD | 94.000 USD | −1,1 % |  |
| Alquiler de oficinas | 14.000 USD | 14.000 USD | +0 % |  |

## 5. Desviaciones relevantes

### Soporte externalizado (−11,6 %)

**Hipótesis:** los datos apuntan a un cambio de actividad, con horas facturadas: 4.200 frente a 4.750 previstos (−11,6 %). Se mantiene estable: tarifa por hora (40 USD).

Cifras que la sostienen: Soporte externalizado: variación de horas facturadas, −11,6 % `operaciones.soporte.horas_facturadas_variacion`; Soporte externalizado: horas facturadas (real), 4.200 `operaciones.soporte.horas_facturadas_real`; Soporte externalizado: horas facturadas (presupuesto), 4.750 `operaciones.soporte.horas_facturadas_presupuesto`; Soporte externalizado: tarifa por hora (real), 40 USD `operaciones.soporte.tarifa_hora_usd_real`.

### Formación corporativa (−20 %)

**Hipótesis:** los datos apuntan a un cambio de actividad, con días de formación impartidos: 12 frente a 15 previstos (−20 %). Se mantiene estable: ingreso medio por día (8.000 EUR).

Cifras que la sostienen: Formación corporativa: variación de días de formación impartidos, −20 % `operaciones.formacion.dias_impartidos_variacion`; Formación corporativa: días de formación impartidos (real), 12 `operaciones.formacion.dias_impartidos_real`; Formación corporativa: días de formación impartidos (presupuesto), 15 `operaciones.formacion.dias_impartidos_presupuesto`; Formación corporativa: ingreso medio por día (real), 8.000 EUR `operaciones.formacion.ingreso_medio_dia_eur_real`.

### Plataforma de búsqueda (JobReach Pro) (+8 %)

**Hipótesis:** los datos apuntan a un cambio del precio unitario. Con las 40 unidades facturadas, el presupuesto equivale a 650 EUR por unidad y se ha facturado a 702 EUR. Es compatible con la misma cantidad a otro precio.

Cifras que la sostienen: Plataforma de búsqueda (JobReach Pro): cantidad facturada, 40 `gastos.es.plataforma_busqueda.cantidad`; Plataforma de búsqueda (JobReach Pro): precio unitario facturado, 702 EUR `gastos.es.plataforma_busqueda.precio`; Plataforma de búsqueda (JobReach Pro): precio que implica el presupuesto con esa cantidad, 650 EUR `gastos.es.plataforma_busqueda.precio_implicito`.

### Telefonía de soporte (VoxCloud Contact) (+6 %)

**Hipótesis:** los datos apuntan a un cambio del precio unitario. Con las 30 unidades facturadas, el presupuesto equivale a 95 USD por unidad y se ha facturado a 100,70 USD. Es compatible con la misma cantidad a otro precio.

Cifras que la sostienen: Telefonía de soporte (VoxCloud Contact): cantidad facturada, 30 `gastos.us.telefonia_soporte.cantidad`; Telefonía de soporte (VoxCloud Contact): precio unitario facturado, 100,70 USD `gastos.us.telefonia_soporte.precio`; Telefonía de soporte (VoxCloud Contact): precio que implica el presupuesto con esa cantidad, 95 USD `gastos.us.telefonia_soporte.precio_implicito`.

## 6. Datos faltantes o dudosos

- **Viajes y desplazamientos**: hay presupuesto (6.000 EUR), pero ningún movimiento válido. No se trata como 0 ni como desviación.

## 7. Anexo de trazabilidad

| Cifra | Valor | Cálculo | Orígenes |
|---|---:|---|---|
| `ingresos.seleccion.presupuesto` | 300.000 EUR | suma | budget.csv:2 |
| `ingresos.seleccion.real` | 312.000 EUR | suma | L0001, L0002, L0003, L0004, L0005, L0006, L0007, L0008, L0009, L0010, L0011, L0012, L0013, L0014, L0015, L0016, L0017, L0018, L0019, L0020, L0021, L0022, L0023, L0024, L0025, L0026 |
| `ingresos.seleccion.desviacion` | 12.000 EUR | real − presupuesto | L0001, L0002, L0003, L0004, L0005, L0006, L0007, L0008, L0009, L0010, L0011, L0012, L0013, L0014, L0015, L0016, L0017, L0018, L0019, L0020, L0021, L0022, L0023, L0024, L0025, L0026, budget.csv:2 |
| `ingresos.seleccion.porcentaje` | +4 % | (real − presupuesto) / presupuesto × 100 | L0001, L0002, L0003, L0004, L0005, L0006, L0007, L0008, L0009, L0010, L0011, L0012, L0013, L0014, L0015, L0016, L0017, L0018, L0019, L0020, L0021, L0022, L0023, L0024, L0025, L0026, budget.csv:2 |
| `ingresos.soporte.presupuesto` | 190.000 USD | suma | budget.csv:3 |
| `ingresos.soporte.real` | 168.000 USD | suma | L0027, L0028, L0029, L0030 |
| `ingresos.soporte.desviacion` | −22.000 USD | real − presupuesto | L0027, L0028, L0029, L0030, budget.csv:3 |
| `ingresos.soporte.porcentaje` | −11,6 % | (real − presupuesto) / presupuesto × 100 | L0027, L0028, L0029, L0030, budget.csv:3 |
| `ingresos.formacion.presupuesto` | 120.000 EUR | suma | budget.csv:4 |
| `ingresos.formacion.real` | 96.000 EUR | suma | L0031, L0032, L0033, L0034 |
| `ingresos.formacion.desviacion` | −24.000 EUR | real − presupuesto | L0031, L0032, L0033, L0034, budget.csv:4 |
| `ingresos.formacion.porcentaje` | −20 % | (real − presupuesto) / presupuesto × 100 | L0031, L0032, L0033, L0034, budget.csv:4 |
| `gastos.es.plataforma_busqueda.presupuesto` | 26.000 EUR | suma | budget.csv:5 |
| `gastos.es.plataforma_busqueda.real` | 28.080 EUR | suma | L0035, L0036 |
| `gastos.es.plataforma_busqueda.desviacion` | 2.080 EUR | real − presupuesto | L0035, L0036, budget.csv:5 |
| `gastos.es.plataforma_busqueda.porcentaje` | +8 % | (real − presupuesto) / presupuesto × 100 | L0035, L0036, budget.csv:5 |
| `gastos.es.plataforma_busqueda.cantidad` | 40 | suma | L0035, L0036 |
| `gastos.es.plataforma_busqueda.precio` | 702 EUR | precio unitario de los movimientos | L0035, L0036 |
| `gastos.es.plataforma_busqueda.precio_implicito` | 650 EUR | presupuesto / cantidad facturada | L0035, L0036, budget.csv:5 |
| `gastos.es.evaluacion_psicometrica.presupuesto` | 11.400 EUR | suma | budget.csv:6 |
| `gastos.es.evaluacion_psicometrica.real` | 11.856 EUR | suma | L0037, L0038 |
| `gastos.es.evaluacion_psicometrica.desviacion` | 456 EUR | real − presupuesto | L0037, L0038, budget.csv:6 |
| `gastos.es.evaluacion_psicometrica.porcentaje` | +4 % | (real − presupuesto) / presupuesto × 100 | L0037, L0038, budget.csv:6 |
| `gastos.es.evaluacion_psicometrica.cantidad` | 300 | suma | L0037, L0038 |
| `gastos.es.evaluacion_psicometrica.precio` | 39,52 EUR | precio unitario de los movimientos | L0037, L0038 |
| `gastos.es.evaluacion_psicometrica.precio_implicito` | 38 EUR | presupuesto / cantidad facturada | L0037, L0038, budget.csv:6 |
| `gastos.es.salas_formacion.presupuesto` | 5.040 EUR | suma | budget.csv:7 |
| `gastos.es.salas_formacion.real` | 5.140,80 EUR | suma | L0039, L0040 |
| `gastos.es.salas_formacion.desviacion` | 100,80 EUR | real − presupuesto | L0039, L0040, budget.csv:7 |
| `gastos.es.salas_formacion.porcentaje` | +2 % | (real − presupuesto) / presupuesto × 100 | L0039, L0040, budget.csv:7 |
| `gastos.es.salas_formacion.cantidad` | 12 | suma | L0039, L0040 |
| `gastos.es.salas_formacion.precio` | 428,40 EUR | precio unitario de los movimientos | L0039, L0040 |
| `gastos.es.salas_formacion.precio_implicito` | 420 EUR | presupuesto / cantidad facturada | L0039, L0040, budget.csv:7 |
| `gastos.es.nomina.presupuesto` | 380.000 EUR | suma | budget.csv:8 |
| `gastos.es.nomina.real` | 383.000 EUR | suma | L0043, L0044 |
| `gastos.es.nomina.desviacion` | 3.000 EUR | real − presupuesto | L0043, L0044, budget.csv:8 |
| `gastos.es.nomina.porcentaje` | +0,8 % | (real − presupuesto) / presupuesto × 100 | L0043, L0044, budget.csv:8 |
| `gastos.es.alquiler.presupuesto` | 18.000 EUR | suma | budget.csv:9 |
| `gastos.es.alquiler.real` | 18.000 EUR | suma | L0045, L0046 |
| `gastos.es.alquiler.desviacion` | 0 EUR | real − presupuesto | L0045, L0046, budget.csv:9 |
| `gastos.es.alquiler.porcentaje` | +0 % | (real − presupuesto) / presupuesto × 100 | L0045, L0046, budget.csv:9 |
| `gastos.es.marketing.presupuesto` | 12.000 EUR | suma | budget.csv:10 |
| `gastos.es.marketing.real` | 12.400 EUR | suma | L0047, L0048 |
| `gastos.es.marketing.desviacion` | 400 EUR | real − presupuesto | L0047, L0048, budget.csv:10 |
| `gastos.es.marketing.porcentaje` | +3,3 % | (real − presupuesto) / presupuesto × 100 | L0047, L0048, budget.csv:10 |
| `gastos.es.viajes.presupuesto` | 6.000 EUR | suma | budget.csv:11 |
| `gastos.us.telefonia_soporte.presupuesto` | 2.850 USD | suma | budget.csv:12 |
| `gastos.us.telefonia_soporte.real` | 3.021 USD | suma | L0041, L0042 |
| `gastos.us.telefonia_soporte.desviacion` | 171 USD | real − presupuesto | L0041, L0042, budget.csv:12 |
| `gastos.us.telefonia_soporte.porcentaje` | +6 % | (real − presupuesto) / presupuesto × 100 | L0041, L0042, budget.csv:12 |
| `gastos.us.telefonia_soporte.cantidad` | 30 | suma | L0041, L0042 |
| `gastos.us.telefonia_soporte.precio` | 100,70 USD | precio unitario de los movimientos | L0041, L0042 |
| `gastos.us.telefonia_soporte.precio_implicito` | 95 USD | presupuesto / cantidad facturada | L0041, L0042, budget.csv:12 |
| `gastos.us.nomina.presupuesto` | 95.000 USD | suma | budget.csv:13 |
| `gastos.us.nomina.real` | 94.000 USD | suma | L0049, L0050 |
| `gastos.us.nomina.desviacion` | −1.000 USD | real − presupuesto | L0049, L0050, budget.csv:13 |
| `gastos.us.nomina.porcentaje` | −1,1 % | (real − presupuesto) / presupuesto × 100 | L0049, L0050, budget.csv:13 |
| `gastos.us.alquiler.presupuesto` | 14.000 USD | suma | budget.csv:14 |
| `gastos.us.alquiler.real` | 14.000 USD | suma | L0051, L0052 |
| `gastos.us.alquiler.desviacion` | 0 USD | real − presupuesto | L0051, L0052, budget.csv:14 |
| `gastos.us.alquiler.porcentaje` | +0 % | (real − presupuesto) / presupuesto × 100 | L0051, L0052, budget.csv:14 |
| `operaciones.seleccion.procesos_cerrados_presupuesto` | 25 | indicador operativo | operations.csv:2 |
| `operaciones.seleccion.procesos_cerrados_real` | 26 | indicador operativo | operations.csv:3 |
| `operaciones.seleccion.procesos_cerrados_variacion` | +4 % | (real − presupuesto) / presupuesto × 100 | operations.csv:3, operations.csv:2 |
| `operaciones.seleccion.honorario_medio_eur_presupuesto` | 12.000 EUR | indicador operativo | operations.csv:4 |
| `operaciones.seleccion.honorario_medio_eur_real` | 12.000 EUR | indicador operativo | operations.csv:5 |
| `operaciones.seleccion.honorario_medio_eur_variacion` | +0 % | (real − presupuesto) / presupuesto × 100 | operations.csv:5, operations.csv:4 |
| `operaciones.soporte.horas_facturadas_presupuesto` | 4.750 | indicador operativo | operations.csv:6 |
| `operaciones.soporte.horas_facturadas_real` | 4.200 | indicador operativo | operations.csv:7 |
| `operaciones.soporte.horas_facturadas_variacion` | −11,6 % | (real − presupuesto) / presupuesto × 100 | operations.csv:7, operations.csv:6 |
| `operaciones.soporte.tarifa_hora_usd_presupuesto` | 40 USD | indicador operativo | operations.csv:8 |
| `operaciones.soporte.tarifa_hora_usd_real` | 40 USD | indicador operativo | operations.csv:9 |
| `operaciones.soporte.tarifa_hora_usd_variacion` | +0 % | (real − presupuesto) / presupuesto × 100 | operations.csv:9, operations.csv:8 |
| `operaciones.formacion.dias_impartidos_presupuesto` | 15 | indicador operativo | operations.csv:10 |
| `operaciones.formacion.dias_impartidos_real` | 12 | indicador operativo | operations.csv:11 |
| `operaciones.formacion.dias_impartidos_variacion` | −20 % | (real − presupuesto) / presupuesto × 100 | operations.csv:11, operations.csv:10 |
| `operaciones.formacion.ingreso_medio_dia_eur_presupuesto` | 8.000 EUR | indicador operativo | operations.csv:12 |
| `operaciones.formacion.ingreso_medio_dia_eur_real` | 8.000 EUR | indicador operativo | operations.csv:13 |
| `operaciones.formacion.ingreso_medio_dia_eur_variacion` | +0 % | (real − presupuesto) / presupuesto × 100 | operations.csv:13, operations.csv:12 |
| `ingresos.soporte.real_eur` | 154.560 EUR | importe en USD × 0,92 | L0027, L0028, L0029, L0030 |
| `consolidado.ingresos.real` | 562.560 EUR | suma en EUR (1 USD = 0,92 EUR) | L0001, L0002, L0003, L0004, L0005, L0006, L0007, L0008, L0009, L0010, L0011, L0012, L0013, L0014, L0015, L0016, L0017, L0018, L0019, L0020, L0021, L0022, L0023, L0024, L0025, L0026, L0027, L0028, L0029, L0030, L0031, L0032, L0033, L0034 |
| `ingresos.soporte.presupuesto_eur` | 174.800 EUR | importe en USD × 0,92 | budget.csv:3 |
| `consolidado.ingresos.presupuesto` | 594.800 EUR | suma en EUR (1 USD = 0,92 EUR) | budget.csv:2, budget.csv:3, budget.csv:4 |
| `consolidado.ingresos.comparable` | 594.800 EUR | suma en EUR (1 USD = 0,92 EUR) | budget.csv:2, budget.csv:3, budget.csv:4 |
| `gastos.us.telefonia_soporte.real_eur` | 2.779,32 EUR | importe en USD × 0,92 | L0041, L0042 |
| `gastos.us.nomina.real_eur` | 86.480 EUR | importe en USD × 0,92 | L0049, L0050 |
| `gastos.us.alquiler.real_eur` | 12.880 EUR | importe en USD × 0,92 | L0051, L0052 |
| `consolidado.gastos.real` | 560.616,12 EUR | suma en EUR (1 USD = 0,92 EUR) | L0035, L0036, L0037, L0038, L0039, L0040, L0043, L0044, L0045, L0046, L0047, L0048, L0041, L0042, L0049, L0050, L0051, L0052 |
| `gastos.us.telefonia_soporte.presupuesto_eur` | 2.622 EUR | importe en USD × 0,92 | budget.csv:12 |
| `gastos.us.nomina.presupuesto_eur` | 87.400 EUR | importe en USD × 0,92 | budget.csv:13 |
| `gastos.us.alquiler.presupuesto_eur` | 12.880 EUR | importe en USD × 0,92 | budget.csv:14 |
| `consolidado.gastos.presupuesto` | 561.342 EUR | suma en EUR (1 USD = 0,92 EUR) | budget.csv:5, budget.csv:6, budget.csv:7, budget.csv:8, budget.csv:9, budget.csv:10, budget.csv:11, budget.csv:12, budget.csv:13, budget.csv:14 |
| `consolidado.gastos.comparable` | 555.342 EUR | suma en EUR (1 USD = 0,92 EUR) | budget.csv:5, budget.csv:6, budget.csv:7, budget.csv:8, budget.csv:9, budget.csv:10, budget.csv:12, budget.csv:13, budget.csv:14 |
| `consolidado.resultado.real` | 1.943,88 EUR | ingresos − gastos | L0001, L0002, L0003, L0004, L0005, L0006, L0007, L0008, L0009, L0010, L0011, L0012, L0013, L0014, L0015, L0016, L0017, L0018, L0019, L0020, L0021, L0022, L0023, L0024, L0025, L0026, L0027, L0028, L0029, L0030, L0031, L0032, L0033, L0034, L0035, L0036, L0037, L0038, L0039, L0040, L0043, L0044, L0045, L0046, L0047, L0048, L0041, L0042, L0049, L0050, L0051, L0052 |
| `consolidado.resultado.presupuesto` | 33.458 EUR | ingresos − gastos | budget.csv:2, budget.csv:3, budget.csv:4, budget.csv:5, budget.csv:6, budget.csv:7, budget.csv:8, budget.csv:9, budget.csv:10, budget.csv:11, budget.csv:12, budget.csv:13, budget.csv:14 |
| `consolidado.resultado.comparable` | 39.458 EUR | ingresos − gastos | budget.csv:2, budget.csv:3, budget.csv:4, budget.csv:5, budget.csv:6, budget.csv:7, budget.csv:8, budget.csv:9, budget.csv:10, budget.csv:12, budget.csv:13, budget.csv:14 |
| `consolidado.ingresos.desviacion` | −32.240 EUR | real − presupuesto comparable | L0001, L0002, L0003, L0004, L0005, L0006, L0007, L0008, L0009, L0010, L0011, L0012, L0013, L0014, L0015, L0016, L0017, L0018, L0019, L0020, L0021, L0022, L0023, L0024, L0025, L0026, L0027, L0028, L0029, L0030, L0031, L0032, L0033, L0034, budget.csv:2, budget.csv:3, budget.csv:4 |
| `consolidado.gastos.desviacion` | 5.274,12 EUR | real − presupuesto comparable | L0035, L0036, L0037, L0038, L0039, L0040, L0043, L0044, L0045, L0046, L0047, L0048, L0041, L0042, L0049, L0050, L0051, L0052, budget.csv:5, budget.csv:6, budget.csv:7, budget.csv:8, budget.csv:9, budget.csv:10, budget.csv:12, budget.csv:13, budget.csv:14 |
| `consolidado.resultado.desviacion` | −37.514,12 EUR | real − presupuesto comparable | L0001, L0002, L0003, L0004, L0005, L0006, L0007, L0008, L0009, L0010, L0011, L0012, L0013, L0014, L0015, L0016, L0017, L0018, L0019, L0020, L0021, L0022, L0023, L0024, L0025, L0026, L0027, L0028, L0029, L0030, L0031, L0032, L0033, L0034, L0035, L0036, L0037, L0038, L0039, L0040, L0043, L0044, L0045, L0046, L0047, L0048, L0041, L0042, L0049, L0050, L0051, L0052, budget.csv:2, budget.csv:3, budget.csv:4, budget.csv:5, budget.csv:6, budget.csv:7, budget.csv:8, budget.csv:9, budget.csv:10, budget.csv:12, budget.csv:13, budget.csv:14 |
