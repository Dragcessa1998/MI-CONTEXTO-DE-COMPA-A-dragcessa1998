# Agente de incorporaciones

Acompaña a cada persona nueva por las ocho etapas del briefing de Nexova, responde a sus dudas con material oficial y avisa a quien corresponde cuando algo se atasca.

## Grafo de etapas

```mermaid
flowchart TD
  I([Alta]) --> E1[1 Bienvenida y trámites]
  E1 --> A1{RR. HH.}
  A1 -- rechaza --> E1
  A1 -- aprueba --> E2[2 Confidencialidad]
  E2 --> A2{RR. HH.}
  A2 -- rechaza --> E2
  A2 -- aprueba --> E3[3 La empresa]
  E3 --> C3{Comprobación, 80 %}
  C3 -- repasa --> C3
  C3 -- supera --> E4[4 Cómo operamos]
  E4 --> C4{Comprobación, 80 %}
  C4 -- repasa --> C4
  C4 -- supera --> E5[5 Tu función]
  E5 --> C5{Comprobación, 80 %}
  C5 -- repasa --> C5
  C5 -- supera --> A5{Responsable directo}
  A5 -- rechaza con comentario --> E5
  A5 -- aprueba --> E6[6 Cómo trabajamos]
  E6 --> C6{Comprobación, 80 %}
  C6 -- repasa --> C6
  C6 -- supera --> E7[7 Lineamientos]
  E7 --> C7{Comprobación, 100 %}
  C7 -- repasa --> C7
  C7 -- supera --> E8[8 Accesos y cierre]
  E8 --> A8{Patricia Solís}
  A8 -- rechaza --> E8
  A8 -- aprueba --> F([Cerrado])
```

El diagrama completo con los nodos reales sale de `python scripts/onboarding.py --graph`.

## Por qué un solo agente

- El recorrido es una secuencia: cada etapa necesita la anterior y no hay trabajo que repartir en paralelo dentro de una incorporación.
- Todas las etapas usan el mismo estado, el mismo material y las mismas reglas. Varios agentes tendrían que sincronizar ese estado sin aportar nada.
- Lo que cambia entre etapas (contenido, umbral, plazo, aprobador) son datos de `stages.py`, no una especialidad distinta.
- Las personas sí van en paralelo: cada incorporación es un hilo independiente del mismo grafo.

Convendría separarlo si una etapa necesitara herramientas o permisos propios que las demás no deben tener.

## Qué decide el código y qué hace el modelo

El código decide el orden, los plazos, las notas, las aprobaciones y los accesos. El modelo solo redacta la respuesta a una duda a partir de las secciones encontradas. Su respuesta se descarta y la duda pasa a Patricia si no cita una sección o incluye una cifra que no está en ella. Sin modelo configurado se devuelve el texto oficial tal cual.

Los accesos (ATS, HubSpot, helpdesk) solo se piden con las etapas 2 y 7 completas. Un intento anterior se rechaza y dice qué falta.

## Prueba de reanudación tras un reinicio

Dos procesos distintos sobre el mismo estado. El primero termina con `os._exit(1)`, sin cerrar nada, después de un fallo en la comprobación de la etapa 5:

```text
proceso 46184: etapa 5 (Tu función), paso 5:check:1, completadas [1, 2, 3, 4]
  primera pregunta: ¿Qué debes haber presentado a los 90 días?
salida 1
proceso 43616: etapa 5 (Tu función), paso 5:check:1, completadas [1, 2, 3, 4]
  primera pregunta: ¿Qué debes haber presentado a los 90 días?
```

Se conserva hasta el número de intento. `test_crash_between_nodes_is_recovered` cubre además una caída a mitad de un paso.

## Una pregunta cubierta y otra que no lo está

```text
¿Cuál es el SLA del soporte?
-> Nexova aporta equipos de agentes que atienden las incidencias de los clientes por teléfono, correo y chat.
   El compromiso (SLA) es resolver en 24 horas. Lo dirige Roberto Díaz.
   Fuente: Cómo operamos › Soporte externalizado

¿Cuántos días de vacaciones tengo?
-> Eso no está en la documentación oficial, así que no te lo puedo responder. Se lo he pasado a Patricia Solís.
   Aviso a patricia.solis@nexova.example: «Onboarding de Lucía Ferrando, pregunta sin respuesta en la documentación»
```

## Uso

```bash
python scripts/onboarding.py --seed       # Valencia, Miami y una bloqueada en la etapa 2
python scripts/onboarding.py --follow-up  # recordatorios y escalados; lo lanza el cron cada hora
cd services/api && pytest tests/test_onboarding.py
```

En el backoffice, `/onboarding` muestra a RR. HH. todas las incorporaciones, a cada responsable lo que espera su decisión y a la persona nueva su recorrido. Los permisos salen del correo con el que se inicia sesión y del rol, nunca del nombre del perfil.

## Datos personales

El alta solo admite nombre, correo, puesto, departamento, oficina, responsable y fecha de inicio. El documento de identidad, los datos bancarios y el salario no tienen campo: el agente solo sabe si el trámite está hecho. Si alguien los escribe en una duda o un comentario, se ocultan antes de guardarlos o enviarlos al modelo.

## Límites actuales

- Los avisos se guardan en un buzón de salida en SQLite; no se envía correo real ni se crean cuentas en los sistemas.
- Los plazos descuentan fines de semana, no festivos.
- Hay dos puestos con documento de función: consultor de selección y SDR. El alta de otro puesto se rechaza hasta que exista el suyo.
- La búsqueda es léxica. Una duda muy alejada de las palabras del material se deriva a Patricia aunque la respuesta exista.
- Las respuestas se han probado con un modelo simulado y sin modelo, no con uno real.
