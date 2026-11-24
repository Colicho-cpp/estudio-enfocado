# Estudio Enfocado

App de escritorio para Windows que ayuda a **arrancar a estudiar** y a ver cómo va el estudio.

La idea central: lo difícil es empezar. Por eso cada sesión (y cada vez que retomas después de una pausa) arranca con un **calentamiento de 10 minutos**. Cuando lo superas, el contador te avisa sutilmente: *"🔥 ¡Ya entraste en calor!"*, y sigue contando el tiempo extra en ritmo.

## Funciones (v0.3)

- **Contador con calentamiento** configurable (10 min por defecto) y **mini contador flotante** siempre visible en una esquina (se puede arrastrar; doble clic abre la ventana).
- **Metas por sesión** (ej: *Leer sección 4.6 de EDO*) con el tiempo invertido en cada una.
- **Materias** como bloques principales, cada una con su color.
- **"Dónde me quedé"**: al terminar escribes una línea y la próxima vez te la muestra al empezar.
- **Estadísticas**: hoy, semana, promedio diario, concentración, últimos 7 días, tiempo por materia y distracciones.
- **Detección de distracciones** (TikTok, Instagram, Facebook, WhatsApp y las que agregues): mira la ventana activa de Windows. No bloquea nada; avisa en el mini contador y con una notificación, congela el contador mientras dura (opcional) y lo registra. Los vistazos de menos de 3 segundos no cuentan.
- **Cierre de sesión** con nota de concentración del 1 al 5 y resumen de distracciones.
- **Rachas** de días seguidos (un día cuenta si superaste el calentamiento) y **mapa de constancia** del último año.
- **Metas semanales por materia** (ej: 6 h de EDO por semana) con barra de progreso.
- **Tiempo estimado contra tiempo real** en cada meta, y un consejo según cuánto sueles desviarte.
- **Descanso proporcional** al pausar: 1 minuto por cada 5 de estudio (50 min → 10 min, máximo 20), con aviso cuando termina.

Los datos se guardan localmente en `%APPDATA%\EstudioEnfocado\estudio.db` (SQLite), fuera del repositorio.

## Cómo usarla

Requiere Python 3.10 o superior.

```powershell
pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File .\crear_acceso_directo.ps1
```

Eso crea el acceso directo **Estudio Enfocado** en el Escritorio. También se puede abrir con `python app.py` o con doble clic en `Iniciar.bat`.

Si mueves la carpeta del proyecto, vuelve a ejecutar `crear_acceso_directo.ps1`.

## Ideas para más adelante

- Empaquetar como `.exe` para usarla en un PC sin Python.
- Sonidos de fondo (lluvia, ruido blanco), exportar a Excel y un atajo de teclado global.
