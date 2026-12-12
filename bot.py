
import os
import json
import asyncio
import tempfile
from datetime import datetime, timedelta, timezone

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.error import TelegramError

from telegram.ext import (
    Application,
    ChatMemberHandler,
    ContextTypes,
    CallbackQueryHandler,
    MessageHandler,
    CommandHandler,
    filters,
)


# ==================================================
# CONFIGURACIÓN
# ==================================================

BOT_TOKEN = os.environ["BOT_TOKEN"]

CANAL_ID = -1002452324945
ADMIN_ID = 8765547410

ARCHIVO_DATOS = "suscriptores.json"

PRECIO = "$30.000 ARS"
DIAS_RENOVACION = 30

MEDIOS_PAGO = {
    "lemon": {
        "nombre": "Lemon",
        "alias": "bravalemon",
    },
    "mp": {
        "nombre": "Mercado Pago",
        "alias": "anttonela1889",
    },
    "binance": {
        "nombre": "Binance",
        "alias": "antonellaautelli595@gmail.com",
    },
    "paypal": {
        "nombre": "PayPal",
        "alias": "monobravo111@gmail.com",
    },
}


# ==================================================
# DATOS
# ==================================================

def ahora():
    return datetime.now(timezone.utc)


def cargar_suscriptores():
    try:
        with open(ARCHIVO_DATOS, "r", encoding="utf-8") as archivo:
            datos = json.load(archivo)
            return datos if isinstance(datos, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def guardar_suscriptores(datos):
    directorio = os.path.dirname(
        os.path.abspath(ARCHIVO_DATOS)
    )

    fd, temporal = tempfile.mkstemp(
        dir=directorio,
        prefix="suscriptores_",
        suffix=".tmp"
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as archivo:
            json.dump(
                datos,
                archivo,
                indent=2,
                ensure_ascii=False
            )
            archivo.flush()
            os.fsync(archivo.fileno())

        os.replace(temporal, ARCHIVO_DATOS)

    finally:
        if os.path.exists(temporal):
            os.remove(temporal)


def teclado_renovar():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "💳 RENOVAR",
                callback_data="renovar"
            )
        ]
    ])


def teclado_pagos():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🍋 Lemon",
                callback_data="pago_lemon"
            ),
            InlineKeyboardButton(
                "💚 Mercado Pago",
                callback_data="pago_mp"
            ),
        ],
        [
            InlineKeyboardButton(
                "🟡 Binance",
                callback_data="pago_binance"
            ),
            InlineKeyboardButton(
                "🔵 PayPal",
                callback_data="pago_paypal"
            ),
        ],
        [
            InlineKeyboardButton(
                "⬅️ Volver",
                callback_data="renovar"
            )
        ]
    ])


def fecha_legible(fecha):
    return fecha.strftime("%d/%m/%Y")


# ==================================================
# INICIO Y MENÚ DEL SUSCRIPTOR
# ==================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    usuario = update.effective_user
    usuario_id = str(usuario.id)

    suscriptores = cargar_suscriptores()
    datos = suscriptores.get(usuario_id)

    if datos and datos.get("vence"):

        vencimiento = datetime.fromisoformat(datos["vence"])

        if vencimiento.tzinfo is None:
            vencimiento = vencimiento.replace(
                tzinfo=timezone.utc
            )

        estado = datos.get("estado", "activo")

        if estado == "activo" and ahora() < vencimiento:
            mensaje = (
                "🤖 BIENVENIDO A TU VIP\n\n"
                "Tu suscripción está activa.\n\n"
                f"📅 Vencimiento: {fecha_legible(vencimiento)}\n"
                f"💰 Renovación: {PRECIO}\n\n"
                "Podés renovar cuando quieras."
            )
        else:
            mensaje = (
                "🤖 BIENVENIDO AL SISTEMA VIP\n\n"
                "Tu acceso está vencido o pendiente de renovación.\n\n"
                f"💰 Renovación: {PRECIO}\n"
                "⏳ Duración: 30 días.\n\n"
                "Elegí RENOVAR para continuar."
            )

        await update.message.reply_text(
            mensaje,
            reply_markup=teclado_renovar()
        )

    else:
        await update.message.reply_text(
            "🤖 BOT VIP ACTIVO\n\n"
            "Si sos miembro del canal, contactate "
            "con administración para gestionar tu acceso."
        )


# ==================================================
# DETECTAR NUEVOS MIEMBROS
# ==================================================

async def nuevo_suscriptor(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    cambio = update.chat_member

    if not cambio or cambio.chat.id != CANAL_ID:
        return

    estado_anterior = cambio.old_chat_member.status
    estado_nuevo = cambio.new_chat_member.status

    usuario = cambio.new_chat_member.user

    if (
        estado_anterior in ("left", "kicked")
        and estado_nuevo in ("member", "restricted")
    ):

        teclado = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "📅 7 días",
                    callback_data=f"duracion_7_{usuario.id}"
                ),
                InlineKeyboardButton(
                    "📅 15 días",
                    callback_data=f"duracion_15_{usuario.id}"
                ),
            ],
            [
                InlineKeyboardButton(
                    "🗓️ 1 mes",
                    callback_data=f"duracion_30_{usuario.id}"
                ),
                InlineKeyboardButton(
                    "🗓️ 2 meses",
                    callback_data=f"duracion_60_{usuario.id}"
                ),
            ],
            [
                InlineKeyboardButton(
                    "✍️ Elegir fecha",
                    callback_data=f"fecha_{usuario.id}"
                )
            ]
        ])

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                "🔔 NUEVO MIEMBRO EN EL VIP\n\n"
                f"👤 Nombre: {usuario.full_name}\n"
                f"📱 Usuario: @{usuario.username or 'Sin usuario'}\n"
                f"🆔 ID: {usuario.id}\n\n"
                "¿Cuánto tiempo tendrá acceso?"
            ),
            reply_markup=teclado
        )


# ==================================================
# CONFIGURAR DURACIÓN O FECHA PERSONALIZADA
# ==================================================

async def elegir_duracion(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    consulta = update.callback_query

    if consulta.from_user.id != ADMIN_ID:
        await consulta.answer(
            "No tenés autorización.",
            show_alert=True
        )
        return

    await consulta.answer()

    partes = consulta.data.split("_")

    if partes[0] == "duracion":

        dias = int(partes[1])
        usuario_id = partes[2]

        vencimiento = ahora() + timedelta(days=dias)

        suscriptores = cargar_suscriptores()

        datos = suscriptores.get(usuario_id, {})

        datos.update({
            "nombre": datos.get("nombre", "Usuario VIP"),
            "vence": vencimiento.isoformat(),
            "estado": "activo",
            "aviso_3_dias": False,
        })

        suscriptores[usuario_id] = datos
        guardar_suscriptores(suscriptores)

        await consulta.edit_message_text(
            "✅ ACCESO CONFIGURADO\n\n"
            f"⏳ Duración: {dias} días\n"
            f"📅 Vence: {fecha_legible(vencimiento)}\n\n"
            "El bot controlará el vencimiento automáticamente."
        )

    elif partes[0] == "fecha":

        usuario_id = partes[1]

        context.user_data[
            "usuario_fecha_personalizada"
        ] = usuario_id

        await consulta.edit_message_text(
            "📅 FECHA PERSONALIZADA\n\n"
            "Escribime la fecha de vencimiento:\n\n"
            "DD/MM/AAAA\n\n"
            "Ejemplo: 15/11/2026"
        )


async def recibir_fecha_personalizada(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    if update.effective_user.id != ADMIN_ID:
        return

    usuario_id = context.user_data.get(
        "usuario_fecha_personalizada"
    )

    if not usuario_id:
        return

    try:
        fecha = datetime.strptime(
            update.message.text.strip(),
            "%d/%m/%Y"
        )

        vencimiento = fecha.replace(
            hour=23,
            minute=59,
            second=59,
            tzinfo=timezone.utc
        )

        suscriptores = cargar_suscriptores()

        datos = suscriptores.get(usuario_id, {})

        datos.update({
            "nombre": datos.get("nombre", "Usuario VIP"),
            "vence": vencimiento.isoformat(),
            "estado": "activo",
            "aviso_3_dias": False,
        })

        suscriptores[usuario_id] = datos
        guardar_suscriptores(suscriptores)

        del context.user_data["usuario_fecha_personalizada"]

        await update.message.reply_text(
            "✅ FECHA CONFIGURADA\n\n"
            f"📅 Vence: {fecha_legible(vencimiento)}\n\n"
            "El bot controlará el vencimiento automáticamente."
        )

    except ValueError:
        await update.message.reply_text(
            "❌ Fecha incorrecta.\n\n"
            "Usá DD/MM/AAAA.\n"
            "Ejemplo: 15/11/2026"
        )


# ==================================================
# RENOVACIONES Y MEDIOS DE PAGO
# ==================================================

async def procesar_renovacion(
    consulta,
    context: ContextTypes.DEFAULT_TYPE
):

    usuario = consulta.from_user
    usuario_id = str(usuario.id)

    suscriptores = cargar_suscriptores()
    datos = suscriptores.get(usuario_id)

    if not datos or not datos.get("vence"):
        await consulta.message.reply_text(
            "No encontramos tu suscripción. "
            "Contactate con administración."
        )
        return

    if consulta.data == "renovar":

        await consulta.message.reply_text(
            "💳 RENOVACIÓN VIP\n\n"
            f"💰 Precio: {PRECIO}\n"
            "⏳ Duración: 30 días.\n\n"
            "Elegí tu medio de pago:",
            reply_markup=teclado_pagos()
        )
        return

    metodo = consulta.data.replace("pago_", "")
    pago = MEDIOS_PAGO.get(metodo)

    if not pago:
        return

    renovacion = datos.get("renovacion", {})

    if renovacion.get("estado") == "pendiente_aprobacion":
        await consulta.message.reply_text(
            "⏳ Ya recibimos tu comprobante.\n\n"
            "Está pendiente de revisión por administración."
        )
        return

    datos["renovacion"] = {
        "estado": "esperando_comprobante",
        "metodo": pago["nombre"],
        "solicitado": ahora().isoformat(),
    }

    guardar_suscriptores(suscriptores)

    await consulta.message.reply_text(
        "💳 DATOS PARA REALIZAR EL PAGO\n\n"
        f"🏦 Medio: {pago['nombre']}\n"
        f"📋 Alias / Cuenta:\n{pago['alias']}\n\n"
        f"💰 IMPORTE: {PRECIO}\n\n"
        "📸 Cuando realices el pago, enviame "
        "la FOTO del comprobante por este chat.\n\n"
        "⚠️ La renovación no se activa hasta "
        "que administración verifique el pago."
    )


# ==================================================
# RECIBIR COMPROBANTE
# ==================================================

async def recibir_comprobante(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    usuario = update.effective_user
    usuario_id = str(usuario.id)

    suscriptores = cargar_suscriptores()
    datos = suscriptores.get(usuario_id)

    if not datos or not datos.get("vence"):
        return

    renovacion = datos.get("renovacion", {})

    if renovacion.get("estado") != "esperando_comprobante":
        await update.message.reply_text(
            "Primero elegí un medio de pago desde RENOVAR."
        )
        return

    foto = update.message.photo[-1]

    renovacion["estado"] = "pendiente_aprobacion"
    renovacion["comprobante"] = foto.file_id
    renovacion["fecha_comprobante"] = ahora().isoformat()

    guardar_suscriptores(suscriptores)

    teclado = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ APROBAR RENOVACIÓN",
                callback_data=f"aprobar_{usuario_id}"
            )
        ],
        [
            InlineKeyboardButton(
                "❌ RECHAZAR PAGO",
                callback_data=f"rechazar_{usuario_id}"
            )
        ]
    ])

    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=foto.file_id,
        caption=(
            "🔔 NUEVO COMPROBANTE DE PAGO\n\n"
            f"👤 Nombre: {usuario.full_name}\n"
            f"📱 Usuario: @{usuario.username or 'Sin usuario'}\n"
            f"🆔 ID: {usuario.id}\n"
            f"🏦 Medio: {renovacion['metodo']}\n"
            f"💰 Importe declarado: {PRECIO}\n\n"
            "⚠️ Verificá el pago en tu cuenta antes de aprobar."
        ),
        reply_markup=teclado
    )

    await update.message.reply_text(
        "✅ COMPROBANTE RECIBIDO\n\n"
        "Tu pago está pendiente de verificación.\n"
        "Te avisaremos cuando sea revisado."
    )


# ==================================================
# APROBAR O RECHAZAR COMPROBANTE
# ==================================================

async def procesar_decision(
    consulta,
    context: ContextTypes.DEFAULT_TYPE
):

    if consulta.from_user.id != ADMIN_ID:
        await consulta.answer(
            "No tenés autorización.",
            show_alert=True
        )
        return

    partes = consulta.data.split("_")
    decision = partes[0]
    usuario_id = partes[1]

    suscriptores = cargar_suscriptores()
    datos = suscriptores.get(usuario_id)

    if not datos:
        await consulta.message.reply_text(
            "No se encontró al suscriptor."
        )
        return

    renovacion = datos.get("renovacion", {})

    if renovacion.get("estado") != "pendiente_aprobacion":
        await consulta.message.reply_text(
            "Esta solicitud ya fue procesada."
        )
        return

    if decision == "rechazar":

        renovacion["estado"] = "rechazado"
        renovacion["rechazado"] = ahora().isoformat()

        guardar_suscriptores(suscriptores)

        try:
            await context.bot.send_message(
                chat_id=int(usuario_id),
                text=(
                    "❌ TU PAGO NO FUE APROBADO\n\n"
                    "Tu comprobante fue rechazado.\n"
                    "Si creés que hubo un error, "
                    "contactate con administración."
                ),
                reply_markup=teclado_renovar()
            )
        except TelegramError as error:
            print("Error notificando rechazo:", error)

        await consulta.edit_message_caption(
            caption=(
                (consulta.message.caption or "")
                + "\n\n❌ COMPROBANTE RECHAZADO"
            ),
            reply_markup=None
        )
        return

    if decision != "aprobar":
        return

    # LA FECHA SE CALCULA DESDE EL VENCIMIENTO ACTUAL
    # O DESDE AHORA, SI YA VENCIÓ.

    vencimiento_anterior = datetime.fromisoformat(
        datos["vence"]
    )

    if vencimiento_anterior.tzinfo is None:
        vencimiento_anterior = vencimiento_anterior.replace(
            tzinfo=timezone.utc
        )

    nuevo_inicio = max(ahora(), vencimiento_anterior)

    nuevo_vencimiento = (
        nuevo_inicio + timedelta(days=DIAS_RENOVACION)
    )

    # ACTUALIZAR SUSCRIPCIÓN

    datos["vence"] = nuevo_vencimiento.isoformat()
    datos["estado"] = "activo"
    datos["aviso_3_dias"] = False

    renovacion["estado"] = "aprobado"
    renovacion["aprobado"] = ahora().isoformat()

    guardar_suscriptores(suscriptores)

    # VERIFICAR SI HAY QUE VOLVER A DAR ACCESO

    enlace = None

    try:
        miembro = await context.bot.get_chat_member(
            chat_id=CANAL_ID,
            user_id=int(usuario_id)
        )

        if miembro.status in ("left", "kicked"):

            if miembro.status == "kicked":
                await context.bot.unban_chat_member(
                    chat_id=CANAL_ID,
                    user_id=int(usuario_id)
                )

            invitacion = await context.bot.create_chat_invite_link(
                chat_id=CANAL_ID,
                member_limit=1,
                expire_date=ahora() + timedelta(days=7)
            )

            enlace = invitacion.invite_link

    except TelegramError as error:
        print("Error recuperando acceso:", error)

    mensaje = (
        "🎉 ¡RENOVACIÓN APROBADA!\n\n"
        "Tu pago fue verificado correctamente.\n\n"
        f"💰 Pago: {PRECIO}\n"
        "⏳ Duración: 30 días\n"
        f"📅 Nuevo vencimiento: {fecha_legible(nuevo_vencimiento)}\n\n"
        "¡Gracias por renovar tu acceso VIP!"
    )

    if enlace:
        mensaje += (
            "\n\n🔗 ENLACE PARA VOLVER A INGRESAR:\n"
            + enlace
        )

    try:
        await context.bot.send_message(
            chat_id=int(usuario_id),
            text=mensaje,
            reply_markup=teclado_renovar()
        )
    except TelegramError as error:
        print("Error enviando aprobación al usuario:", error)

    await consulta.edit_message_caption(
        caption=(
            (consulta.message.caption or "")
            + "\n\n✅ RENOVACIÓN APROBADA\n"
            f"📅 Nuevo vencimiento: {fecha_legible(nuevo_vencimiento)}"
        ),
        reply_markup=None
    )


# ==================================================
# AVISOS AUTOMÁTICOS Y VENCIMIENTOS
# ==================================================

async def revisar_vencimientos(
    context: ContextTypes.DEFAULT_TYPE
):

    suscriptores = cargar_suscriptores()
    momento = ahora()
    cambios = False

    for usuario_id, datos in suscriptores.items():

        if datos.get("estado") == "vencido":
            continue

        if not datos.get("vence"):
            continue

        vencimiento = datetime.fromisoformat(datos["vence"])

        if vencimiento.tzinfo is None:
            vencimiento = vencimiento.replace(
                tzinfo=timezone.utc
            )

        restante = vencimiento - momento

        # AVISO 3 DÍAS ANTES

        if (
            timedelta(0) < restante <= timedelta(days=3)
            and not datos.get("aviso_3_dias", False)
        ):

            try:
                await context.bot.send_message(
                    chat_id=int(usuario_id),
                    text=(
                        "⏰ ¡TU SUSCRIPCIÓN ESTÁ POR VENCER!\n\n"
                        "Te quedan 3 días o menos de acceso.\n\n"
                        f"💰 Renovación: {PRECIO}\n"
                        "⏳ Duración: 30 días.\n\n"
                        "Podés renovar desde este botón:"
                    ),
                    reply_markup=teclado_renovar()
                )

                datos["aviso_3_dias"] = True
                cambios = True

            except TelegramError as error:
                print(
                    f"Error enviando aviso a {usuario_id}: {error}"
                )

        # EXPULSIÓN AUTOMÁTICA

        if momento >= vencimiento:

            try:
                await context.bot.ban_chat_member(
                    chat_id=CANAL_ID,
                    user_id=int(usuario_id)
                )

                datos["estado"] = "vencido"
                cambios = True

                await context.bot.send_message(
                    chat_id=ADMIN_ID,
                    text=(
                        "⛔ ACCESO VENCIDO\n\n"
                        f"🆔 Usuario: {usuario_id}\n"
                        f"📅 Vencimiento: {fecha_legible(vencimiento)}"
                    )
                )

                try:
                    await context.bot.send_message(
                        chat_id=int(usuario_id),
                        text=(
                            "⛔ TU SUSCRIPCIÓN VENCIÓ\n\n"
                            f"Podés renovar por {PRECIO} "
                            "para recuperar tu acceso."
                        ),
                        reply_markup=teclado_renovar()
                    )
                except TelegramError as error:
                    print("Error notificando vencimiento:", error)

            except TelegramError as error:
                print(
                    f"Error expulsando a {usuario_id}: {error}"
                )

    if cambios:
        guardar_suscriptores(suscriptores)


# ==================================================
# BOT PRINCIPAL
# ==================================================

async def main():

    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    application.add_handler(
        CommandHandler("start", start)
    )

    application.add_handler(
        ChatMemberHandler(
            nuevo_suscriptor,
            ChatMemberHandler.CHAT_MEMBER
        )
    )

    # Botones de renovación y pagos
    application.add_handler(
        CallbackQueryHandler(
            callback_renovaciones,
            pattern=r"^(renovar|pago_)"
        )
    )

    # Botones de aprobación y rechazo
    application.add_handler(
        CallbackQueryHandler(
            callback_decisiones,
            pattern=r"^(aprobar_|rechazar_)"
        )
    )

    # Botones de duración y fecha
    application.add_handler(
        CallbackQueryHandler(
            callback_duracion,
            pattern=r"^(duracion_|fecha_)"
        )
    )

    # Recibir comprobantes fotográficos
    application.add_handler(
        MessageHandler(
            filters.PHOTO & filters.ChatType.PRIVATE,
            recibir_comprobante
        )
    )

    # Fechas personalizadas
    application.add_handler(
        MessageHandler(
            filters.TEXT
            & ~filters.COMMAND
            & filters.ChatType.PRIVATE,
            recibir_fecha_personalizada
        )
    )

    application.job_queue.run_repeating(
        revisar_vencimientos,
        interval=3600,
        first=10
    )

    print("BOT VIP INICIADO")
    print("CONTROL DE VENCIMIENTOS ACTIVO")
    print("RENOVACIONES ACTIVAS")

    await application.initialize()
    await application.start()

    await application.updater.start_polling(
        allowed_updates=[
            "chat_member",
            "callback_query",
            "message"
        ]
    )

    await asyncio.Event().wait()


# ==================================================
# ADAPTADORES DE BOTONES
# ==================================================

async def callback_renovaciones(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    consulta = update.callback_query
    await consulta.answer()
    await procesar_renovacion(consulta, context)


async def callback_decisiones(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    consulta = update.callback_query

    if consulta.from_user.id != ADMIN_ID:
        await consulta.answer(
            "No tenés autorización.",
            show_alert=True
        )
        return

    await consulta.answer()
    await procesar_decision(consulta, context)


async def callback_duracion(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await elegir_duracion(update, context)


if __name__ == "__main__":
    asyncio.run(main())
