import io
import json
import re
from datetime import datetime, timezone

import discord
from discord.ext import commands
from discord import PermissionOverwrite, SelectOption

# ==========================================
# CONFIG
# ==========================================

import os
TOKEN = os.getenv("DISCORD_TOKEN")

# ---- Padrão visual
EMBED_COLOR = discord.Color(0x2b2d31)

def create_embed(title=None, description=None, *, color=EMBED_COLOR, timestamp=None):
    return discord.Embed(
        title=title,
        description=description,
        color=color,
        timestamp=timestamp
    )

# ---- Auto cargo
AUTOROLE_ID = 1438235578201145524

# ---- Boas-vindas
WELCOME_CHANNEL_ID = 1437653030517477467
WELCOME_BANNER_URL = "https://i.ibb.co/Psg9hhbP/Bem-vindo-SRP-1.png"

# ---- Convites
INVITE_LOG_CHANNEL_ID = 1437680647018647612
INVITE_DB_FILE = "invite_stats.json"

# ---- Tickets
TICKET_CATEGORY_ID = 1438296679832092723
TICKET_LOG_CHANNEL_ID = 1438297407891968060
TICKET_PANEL_BANNER_URL = "https://i.ibb.co/ch5khQYg/Banner-Ticket.png"

# Se quiser que alguém veja todos os tickets além dos cargos específicos:
GLOBAL_TICKET_STAFF_ROLE_IDS = []

# Canais citados na mensagem de boas-vindas
RULES_CHANNEL_ID = 1437653339394412554
STATUS_CHANNEL_ID = 1474483294962974751
UPDATES_CHANNEL_IDS = [
    1437649084738699326,
    1437653798402265210,
    1437650313594015865,
]
SUPPORT_CHANNEL_IDS = [
    1437662497976090654,
    1437891702474936412,
]

# Configuração das centrais
TICKET_OPTIONS = {
    "suporte_tecnico": {
        "label": "Suporte Técnico / Dúvidas",
        "description": "Suporte geral para dúvidas e problemas técnicos.",
        "emoji": "🛠️",
        "allowed_role_ids": [1437994080306204672, 1440962686400598068, 1485798028467241021],
        "template": "Olá Cidadão. Diga com clareza sua dúvida ou descreva seu problema.",
    },
    "denunciar_players": {
        "label": "Denunciar Players",
        "description": "Envie denúncias contra players.",
        "emoji": "⚖️",
        "allowed_role_ids": [1437994080306204672, 1440962686400598068, 1485798028467241021],
        "template": (
            "**Modelo de denúncia**\n"
            "- Seu Nick/IDF:\n"
            "- Nick/IDF do acusado:\n"
            "- Motivo da denúncia:\n"
            "- Data do ocorrido:\n"
            "- Provas:\n"
        ),
    },
    "denunciar_orgs_corps": {
        "label": "Denunciar Orgs / Corps",
        "description": "Denúncias contra organizações e corporações.",
        "emoji": "🏛️",
        "allowed_role_ids": [1440962686400598068, 1438000718232682506],
        "template": (
            "**Modelo de denúncia**\n"
            "- Seu Nick/IDF:\n"
            "- Nome/ID da org acusada:\n"
            "- Motivo da denúncia:\n"
            "- Data do ocorrido:\n"
            "- Provas:\n"
        ),
    },
    "denunciar_staffs": {
        "label": "Denunciar Staffs",
        "description": "Canal exclusivo para denúncias contra staffs.",
        "emoji": "🛡️",
        "allowed_role_ids": [1473481504008044686],
        "template": (
            "**Modelo de denúncia**\n"
            "- Seu Nick/IDF:\n"
            "- Nick/IDF do Staff acusado:\n"
            "- Motivo da denúncia:\n"
            "- Data do ocorrido:\n"
            "- Provas:\n"
        ),
    },
    "revogar_punicao": {
        "label": "Revogar Punição",
        "description": "Solicite revisão de punição.",
        "emoji": "📄",
        "allowed_role_ids": [1437994080306204672, 1440962686400598068, 1485798028467241021],
        "template": (
            "**Modelo de revisão**\n"
            "- Seu Nick/IDF:\n"
            "- Nick/IDF do Admin que puniu:\n"
            "- Motivo da punição:\n"
            "- Data do ocorrido:\n"
            "- Print da punição:\n"
        ),
    },
    "compras": {
        "label": "Compras",
        "description": "Canal de compras e atendimento da fundação.",
        "emoji": "💰",
        "allowed_role_ids": [],
        "template": "Especifique o que deseja comprar e aguarde atendimento da fundação com as demais informações.",
    },
}

# ==========================================
# BOT
# ==========================================

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

invite_cache = {}
ticket_open_data = {}  # channel_id -> {"author_id", "type_key", "opened_at_iso"}

# ==========================================
# HELPERS
# ==========================================

def now_utc() -> datetime:
    return datetime.now(timezone.utc)

def fmt_dt_br(dt: datetime) -> str:
    return dt.astimezone().strftime("%d/%m/%Y às %H:%M:%S")

def sanitize_channel_name(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\- ]", "", text)
    text = text.replace(" ", "-")
    text = re.sub(r"-+", "-", text).strip("-")
    return text or "usuario"

def load_invite_db() -> dict:
    try:
        with open(INVITE_DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def save_invite_db(data: dict) -> None:
    with open(INVITE_DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def increment_user_invites(user_id: int) -> int:
    data = load_invite_db()
    key = str(user_id)
    if key not in data:
        data[key] = {"total_invites": 0}
    data[key]["total_invites"] += 1
    save_invite_db(data)
    return data[key]["total_invites"]

def make_welcome_text(member: discord.Member) -> str:
    updates = "\n".join(f"- <#{cid}>" for cid in UPDATES_CHANNEL_IDS)
    support = "\n".join(f"- <#{cid}>" for cid in SUPPORT_CHANNEL_IDS)

    return (
        f"Bem-vindo a comunidade Schild Roleplay! 🇩🇪\n"
        f"Olá, {member.mention}, leia com atenção nossas instruções abaixo.\n\n"
        f"📌 **O que você precisa saber agora:**\n"
        f"📜 <#{RULES_CHANNEL_ID}>\n"
        f"🎮 **Como Jogar:** Verifique se nosso servidor está online em: <#{STATUS_CHANNEL_ID}>\n\n"
        f"📢 **Fique por dentro:** Seja atento aos canais de atualizações, avisos e spoilers!\n"
        f"{updates}\n\n"
        f"🛠 **Precisa de uma mãozinha?**\n"
        f"Nossa equipe staff está sempre disponível. Se tiver dúvidas sobre o servidor, sinta-se à vontade para se informar nos meios de suporte.\n"
        f"{support}\n\n"
        f"♥ Obrigado por nos escolher para ser o seu novo lar no SA-MP. Nos vemos nas ruas!\n"
        f"**Atenciosamente,**\n"
        f"**Equipe de Administração – Schild Roleplay**"
    )

async def refresh_guild_invites(guild: discord.Guild):
    try:
        invites = await guild.invites()
        invite_cache[guild.id] = {invite.code: invite.uses for invite in invites}
    except discord.Forbidden:
        print(f"[WARN] Sem permissão para ler convites em {guild.name}.")
    except Exception as e:
        print(f"[WARN] Falha ao atualizar convites de {guild.name}: {e}")

async def find_used_invite(guild: discord.Guild):
    try:
        before = invite_cache.get(guild.id, {})
        current_invites = await guild.invites()
        after = {invite.code: invite.uses for invite in current_invites}

        used_invite = None
        for invite in current_invites:
            old_uses = before.get(invite.code, 0)
            if invite.uses > old_uses:
                used_invite = invite
                break

        invite_cache[guild.id] = after

        if used_invite and used_invite.inviter:
            total = increment_user_invites(used_invite.inviter.id)
            return used_invite, used_invite.inviter, total

        return None, None, None
    except discord.Forbidden:
        return None, None, None
    except Exception:
        return None, None, None

async def build_transcript_file(channel: discord.TextChannel) -> discord.File:
    messages = []
    async for msg in channel.history(limit=None, oldest_first=True):
        created = msg.created_at.astimezone().strftime("%d/%m/%Y %H:%M:%S")
        content = msg.content if msg.content else "[sem texto]"

        attachments_text = ""
        if msg.attachments:
            attachments_text = "\n".join(
                f"  [Anexo] {att.filename}: {att.url}" for att in msg.attachments
            )

        embeds_text = ""
        if msg.embeds:
            embeds_text = "\n".join("  [Embed enviado]" for _ in msg.embeds)

        messages.append(
            f"[{created}] {msg.author} ({msg.author.id})\n"
            f"{content}\n"
            f"{attachments_text}\n"
            f"{embeds_text}\n"
            f"{'-' * 60}\n"
        )

    transcript_content = "".join(messages) if messages else "Sem mensagens no ticket."
    buffer = io.BytesIO(transcript_content.encode("utf-8"))
    filename = f"transcript-{channel.name}.txt"
    return discord.File(buffer, filename=filename)

async def send_ticket_log(
    guild: discord.Guild,
    channel_name: str,
    author_id: int,
    closed_by: discord.abc.User,
    opened_at: datetime,
    closed_at: datetime,
    transcript_file: discord.File | None = None,
):
    log_channel = guild.get_channel(TICKET_LOG_CHANNEL_ID)
    if not isinstance(log_channel, discord.TextChannel):
        return

    author = guild.get_member(author_id)
    author_text = f"{author.mention} ({author.id})" if author else f"ID {author_id}"

    embed = create_embed(
        title="📁 Ticket Fechado",
        color=EMBED_COLOR,
        timestamp=closed_at,
    )
    embed.add_field(name="Nome do ticket", value=channel_name, inline=False)
    embed.add_field(name="Autor do ticket", value=author_text, inline=False)
    embed.add_field(name="Fechado por", value=f"{closed_by.mention} ({closed_by.id})", inline=False)
    embed.add_field(name="Abertura", value=fmt_dt_br(opened_at), inline=True)
    embed.add_field(name="Fechamento", value=fmt_dt_br(closed_at), inline=True)

    if transcript_file:
        await log_channel.send(embed=embed, file=transcript_file)
    else:
        await log_channel.send(embed=embed)

def build_ticket_embed() -> discord.Embed:
    embed = create_embed(
        title="🎟️ - Sistema de Tickets",
        description=(
            "Precisa de ajuda?\n\n"
            "Abra um ticket!\n"
            "**Use este sistema para suporte, denúncias, dúvidas ou problemas no servidor.**\n\n"
            "A equipe de Suporte Schild Roleplay responderá o mais rápido possível.\n\n"
            "🛡️ Schild Roleplay — Protegendo sua diversão!"
        ),
        color=EMBED_COLOR,
    )
    embed.set_image(url=TICKET_PANEL_BANNER_URL)
    return embed

# ==========================================
# TICKET UI
# ==========================================

class CloseTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Fechar Ticket",
        emoji="🔒",
        style=discord.ButtonStyle.danger,
        custom_id="schild_close_ticket"
    )
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel) or not interaction.guild:
            await interaction.response.send_message("Não foi possível fechar este ticket.", ephemeral=True)
            return

        data = ticket_open_data.get(channel.id)
        if not data:
            await interaction.response.send_message("Dados do ticket não encontrados.", ephemeral=True)
            return

        await interaction.response.send_message("Fechando ticket e gerando transcript...", ephemeral=True)

        opened_at = datetime.fromisoformat(data["opened_at_iso"])
        closed_at = now_utc()

        transcript_for_log = await build_transcript_file(channel)

        author_member = interaction.guild.get_member(data["author_id"])
        if author_member:
            try:
                transcript_for_dm = await build_transcript_file(channel)
                dm_embed = create_embed(
                    title="📄 Transcript do seu ticket",
                    description=(
                        f"Seu ticket `{channel.name}` foi fechado.\n"
                        f"Segue em anexo o histórico completo da conversa."
                    ),
                    color=EMBED_COLOR,
                    timestamp=closed_at,
                )
                await author_member.send(embed=dm_embed, file=transcript_for_dm)
            except discord.Forbidden:
                pass
            except Exception:
                pass

        await send_ticket_log(
            guild=interaction.guild,
            channel_name=channel.name,
            author_id=data["author_id"],
            closed_by=interaction.user,
            opened_at=opened_at,
            closed_at=closed_at,
            transcript_file=transcript_for_log,
        )

        ticket_open_data.pop(channel.id, None)
        await channel.delete(reason=f"Ticket fechado por {interaction.user} ({interaction.user.id})")


class TicketSelect(discord.ui.Select):
    def __init__(self):
        options = [
            SelectOption(
                label=config["label"],
                description=config["description"][:100],
                emoji=config["emoji"],
                value=key,
            )
            for key, config in TICKET_OPTIONS.items()
        ]

        super().__init__(
            placeholder="Selecione a central desejada...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="schild_ticket_select"
        )

    async def callback(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Este menu só pode ser usado no servidor.", ephemeral=True)
            return

        selected_key = self.values[0]
        config = TICKET_OPTIONS[selected_key]

        category = interaction.guild.get_channel(TICKET_CATEGORY_ID)
        if not isinstance(category, discord.CategoryChannel):
            await interaction.response.send_message(
                "A categoria dos tickets não foi configurada corretamente.",
                ephemeral=True
            )
            return

        expected_name = f"{selected_key}-{sanitize_channel_name(interaction.user.name)}"
        for ch in category.text_channels:
            if ch.name == expected_name:
                await interaction.response.send_message(
                    f"Você já possui um ticket aberto nesta central: {ch.mention}",
                    ephemeral=True
                )
                return

        overwrites = {
            interaction.guild.default_role: PermissionOverwrite(view_channel=False),
            interaction.user: PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
                embed_links=True,
            ),
            interaction.guild.me: PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True,
                manage_messages=True,
                attach_files=True,
                embed_links=True,
            ),
        }

        for role_id in GLOBAL_TICKET_STAFF_ROLE_IDS:
            role = interaction.guild.get_role(role_id)
            if role:
                overwrites[role] = PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True,
                    manage_messages=True,
                )

        for role_id in config["allowed_role_ids"]:
            role = interaction.guild.get_role(role_id)
            if role:
                overwrites[role] = PermissionOverwrite(
                    view_channel=True,
                    send_messages=True,
                    read_message_history=True,
                    manage_messages=True,
                )

        channel_name = expected_name
        ticket_channel = await interaction.guild.create_text_channel(
            name=channel_name,
            category=category,
            overwrites=overwrites,
            topic=f"Ticket {config['label']} | Autor: {interaction.user} ({interaction.user.id})",
            reason=f"Ticket aberto por {interaction.user} na central {config['label']}",
        )

        opened_at = now_utc()
        ticket_open_data[ticket_channel.id] = {
            "author_id": interaction.user.id,
            "type_key": selected_key,
            "opened_at_iso": opened_at.isoformat(),
        }

        await interaction.response.send_message(
            f"Seu ticket foi criado com sucesso: {ticket_channel.mention}",
            ephemeral=True
        )

        embed = create_embed(
            title=f"{config['emoji']} {config['label']}",
            description=(
                f"Olá {interaction.user.mention}, seu ticket foi aberto com sucesso.\n\n"
                f"{config['template']}"
            ),
            color=EMBED_COLOR,
            timestamp=opened_at,
        )
        embed.set_footer(text=f"Autor: {interaction.user} | ID: {interaction.user.id}")

        await ticket_channel.send(
            content=interaction.user.mention,
            embed=embed,
            view=CloseTicketView()
        )

        log_channel = interaction.guild.get_channel(TICKET_LOG_CHANNEL_ID)
        if isinstance(log_channel, discord.TextChannel):
            open_embed = create_embed(
                title="📂 Ticket Aberto",
                color=EMBED_COLOR,
                timestamp=opened_at,
            )
            open_embed.add_field(name="Nome do ticket", value=ticket_channel.name, inline=False)
            open_embed.add_field(name="Autor", value=f"{interaction.user.mention} ({interaction.user.id})", inline=False)
            open_embed.add_field(name="Central", value=config["label"], inline=False)
            open_embed.add_field(name="Abertura", value=fmt_dt_br(opened_at), inline=False)
            await log_channel.send(embed=open_embed)


class TicketPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketSelect())


# ==========================================
# EVENTS
# ==========================================

@bot.event
async def on_ready():
    print(f"Bot online como {bot.user} ({bot.user.id})")
    bot.add_view(TicketPanelView())
    bot.add_view(CloseTicketView())

    for guild in bot.guilds:
        await refresh_guild_invites(guild)

@bot.event
async def on_guild_join(guild: discord.Guild):
    await refresh_guild_invites(guild)

@bot.event
async def on_invite_create(invite: discord.Invite):
    await refresh_guild_invites(invite.guild)

@bot.event
async def on_invite_delete(invite: discord.Invite):
    await refresh_guild_invites(invite.guild)

@bot.event
async def on_member_join(member: discord.Member):
    role = member.guild.get_role(AUTOROLE_ID)
    if role:
        try:
            await member.add_roles(role, reason="AutoSet de cargo ao entrar no servidor")
        except discord.Forbidden:
            print("[WARN] Sem permissão para adicionar o cargo automático.")
        except Exception as e:
            print(f"[WARN] Erro ao adicionar auto cargo: {e}")

    welcome_channel = member.guild.get_channel(WELCOME_CHANNEL_ID)
    if isinstance(welcome_channel, discord.TextChannel):
        embed = create_embed(
            title="Bem-vindo(a)! 🇩🇪",
            description=make_welcome_text(member),
            color=EMBED_COLOR,
            timestamp=now_utc(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_image(url=WELCOME_BANNER_URL)
        embed.set_footer(text=f"ID do membro: {member.id}")
        await welcome_channel.send(embed=embed)

    invite_channel = member.guild.get_channel(INVITE_LOG_CHANNEL_ID)
    if isinstance(invite_channel, discord.TextChannel):
        used_invite, inviter, total = await find_used_invite(member.guild)

        if inviter and used_invite:
            embed = create_embed(
                title="📨 Novo membro entrou por convite",
                description=(
                    f"{member.mention} entrou no servidor.\n\n"
                    f"**Convidado por:** {inviter.mention} (`{inviter.id}`)\n"
                    f"**Código do convite:** `{used_invite.code}`\n"
                    f"**Convites totais do usuário:** **{total}**"
                ),
                color=EMBED_COLOR,
                timestamp=now_utc(),
            )
        else:
            embed = create_embed(
                title="📨 Novo membro entrou",
                description=(
                    f"{member.mention} entrou no servidor.\n\n"
                    f"Não foi possível identificar qual convite foi usado."
                ),
                color=EMBED_COLOR,
                timestamp=now_utc(),
            )

        embed.set_thumbnail(url=member.display_avatar.url)
        await invite_channel.send(embed=embed)

@bot.event
async def on_member_remove(member: discord.Member):
    await refresh_guild_invites(member.guild)

# ==========================================
# COMMANDS
# ==========================================

@bot.command(name="painel_ticket")
@commands.has_permissions(administrator=True)
async def painel_ticket(ctx: commands.Context):
    embed = build_ticket_embed()
    await ctx.send(embed=embed, view=TicketPanelView())

@painel_ticket.error
async def painel_ticket_error(ctx: commands.Context, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("Você precisa de permissão de administrador para usar esse comando.")
    else:
        await ctx.send("Ocorreu um erro ao enviar o painel de tickets.")
        
bot.run(TOKEN)