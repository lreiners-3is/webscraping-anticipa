# Webscraping Anticipa

Recolección automatizada de alertas y boletines públicos para un sistema de consulta documental. Las salidas se guardan en Google Drive.

## Contenido

| Archivo | Para qué sirve |
|---|---|
| `Webscraping_Consolidado.ipynb` | Proceso de extracción, con sus tres módulos |
| `scripts/ejecutar_notebook.py` | Ejecuta el notebook en GitHub Actions |
| `.github/workflows/extraccion.yml` | Flujo principal de extracción |
| `.github/workflows/prueba-conexion.yml` | Prueba manual de conexión con las fuentes |

## Ejecución

Desde la pestaña **Actions**, flujo **Extracción**, botón **Run workflow**. Si un módulo falla, los demás siguen y la ejecución queda marcada con error.

## Claves

Este repositorio es público y no debe contener claves, datos ni salidas. El acceso a Drive se guarda en el GitHub Secret `RCLONE_CONF`.

## Módulo 10 de SENAMHI · Avisos hidrológicos de Perú

**En pausa desde el 1 de enero de 2027.** Podríamos recibir acceso a una API directa, todavía sin confirmar. Aplazamos la integración para evaluar esa fuente antes de mantener un conector propio. El módulo 10 queda reservado y fuera de la ejecución automática. Los módulos 7 y 8 de SENAMHI siguen activos.

### Cómo funcionaba el prototipo local

1. Consultaba mediante GET [los avisos hidrológicos de SENAMHI](https://servicios.senamhi.gob.pe/api/hydrology/warnings) sin clave, con tres intentos de hasta 60 segundos cada uno. La consulta devolvía avisos activos por estación sobre el nivel o caudal de un río. No se validó el acceso al historial.
2. Conservaba los estados `Vigente` y `Emitido` y descartaba avisos vencidos según la hora de Perú. Guardaba número, título, estado, plazo, río, estación y código, departamento, dirección zonal, coordenadas y fechas de emisión, inicio y fin en texto original y formato ISO.
3. Convertía la severidad en amarillo (2, moderada), naranja (3, fuerte) o rojo (4, extrema). Ordenaba los avisos por gravedad y calculaba una huella del conjunto para detectar cambios.
4. Cuando cambiaban los avisos, reemplazaba `OUTPUT/senamhi_avisos_hidrologicos/senamhi_avisos_hidrologicos.json` y el PDF del mismo nombre, agrupado por departamento.

La prueba local del 2 de diciembre de 2026 registró ocho avisos, dos extremos, dos fuertes y cuatro moderados. En esas pruebas el servicio no respondía desde los servidores de GitHub, por lo que se había previsto usar el equipo local de SENAMHI.

### Para retomar el trabajo

Confirmar la disponibilidad de la API directa, sus requisitos de acceso y la cobertura por estación. Comparar estados, unidades, niveles y zonas horarias con la fuente pública. Verificar que una respuesta vacía válida se distinga de un error de conexión y que un fallo conserve los últimos archivos válidos.

Una vez elegida la fuente, probar la conectividad desde el entorno de ejecución. Si se mantiene el equipo local, integrar `ejecutar_senamhi_hidro()` en `Webscraping_Consolidado.ipynb`, registrar `EJECUTAR_SENAMHI_HIDRO` en `scripts/ejecutar_senamhi.py` e incluir la carpeta en `.github/workflows/senamhi.yml`. Validar el JSON, el PDF y la sincronización con Drive antes de activar el módulo.
