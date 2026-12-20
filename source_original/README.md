# Código original recuperado

`create_auditorio_model.py` es el archivo original incluido en el paquete de la versión de 65 mm. Se conserva sin modificar como documento del proceso. Es una reconstrucción paramétrica anterior y no reproduce necesariamente los modelos posteriores de 70 mm basados en otras geometrías.

Para instalar las dependencias en un entorno virtual:

```bash
python -m pip install -r source_original/requirements.txt
```

El programa original escribe en `/mnt/data` y puede necesitar bastante memoria y tiempo para generar las mallas. Antes de ejecutarlo en otro equipo, adapta las rutas `/mnt/data/...` al directorio de salida deseado. Los valores de `PITCH` y `STEP_PITCH` controlan la resolución de las mallas. No se ha verificado aquí la ejecución completa ni la reproducción exacta de los STL incluidos.
