# Auditorio de Tenerife en miniatura

Una maqueta del Auditorio de Tenerife, creada para llevar a la impresión 3D uno de mis edificios favoritos. Este repositorio reúne los modelos y el código recuperado durante el proceso, desde los primeros ensayos hasta distintas versiones de aproximadamente 70 mm.

![Fotografía de referencia del Auditorio](imagenes/referencia-01.webp)

## El proyecto

El objetivo es conservar la silueta de la gran cubierta curva, las formas de la fachada y la identidad del edificio en una pieza pequeña. Algunos detalles se han adaptado a la escala y a las necesidades de impresión; los modelos son interpretaciones, no planos arquitectónicos exactos.

## Archivos

- **[models/](models/)**: versiones STL, incluidos dos modelos denominados `REAL_70mm`. El archivo `(2)(1)` mide aproximadamente 70 × 52,53 × 34,31 mm; el otro, 70 × 52,76 × 34,65 mm. Comprueba visualmente cuál prefieres.
- **[source_original/](source_original/)**: script Python original recuperado de una versión anterior de 65 mm y sus dependencias. No se ha recuperado el código que produjo las modificaciones posteriores de 70 mm.
- **[other/](other/)**: archivo STEP facetado e informes de la versión de 65 mm.
- **[imagenes/](imagenes/)**: imágenes aportadas como referencias visuales.

Los nombres de archivo originales se mantienen para facilitar la identificación de cada versión. `Auditorio(1).stl` tiene unas dimensiones numéricas muy superiores a las de las miniaturas; comprueba la escala antes de utilizarlo.

## Preparación para impresión

Abre el STL elegido en Bambu Studio o Blender, comprueba la escala y revisa las paredes finas, la cubierta y los soportes en la vista previa del laminador. El tamaño previsto de las versiones `REAL_70mm` es de 70 mm de longitud; el formato STL no guarda unidades de forma inequívoca. Los informes disponibles corresponden a modelos concretos y no garantizan la impresión de otras versiones.

## Código recuperado

El script original requiere Python, NumPy, SciPy, scikit-image, trimesh y Pillow. Consulta [source_original/README.md](source_original/README.md) antes de ejecutarlo: incluye rutas específicas del entorno donde se creó.

## Referencias visuales

![Referencia visual 2](imagenes/referencia-02.webp)

![Referencia visual 3](imagenes/referencia-03.webp)

![Referencia visual 4](imagenes/referencia-04.webp)

Las imágenes se incluyen como referencias facilitadas para este proyecto. La autoría y las condiciones de reutilización de cada imagen no se han verificado; conviene comprobarlas antes de publicar el repositorio.
