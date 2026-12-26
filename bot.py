"""
🪖 Bot do Exército Brasileiro (Roblox) — discord.py 2.x

Recursos:
  • Painel de PINGS com botões (clique para pegar/remover o cargo de aviso)
  • Patentes militares (promover / rebaixar / definir)
  • Recrutamento por ticket (botão -> ficha -> canal privado -> aceitar/recusar)
  • Treinos/eventos com botões de presença (Vou / Não vou)
  • Verificação de nick do Roblox (API pública)
  • Moderação (kick, ban, timeout, limpar, avisos)
  • XP / nível / ranking, boas-vindas, logs e status rotativo
"""
from __future__ import annotations

import base64
import json
import logging
import os
import random
import re
import time
import unicodedata
from datetime import timedelta
from pathlib import Path

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands, tasks

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv é opcional
    pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("exercito")

# ──────────────────────────── CONFIGURAÇÃO ────────────────────────────
TOKEN = os.getenv("DISCORD_TOKEN", "")
GUILD_ID = int(os.getenv("GUILD_ID", "0") or 0)  # opcional: sincroniza comandos instantaneamente
GUILD_IDS = {
    1503467730974539958,  # Servidor solicitado pelo usuário
}
if GUILD_ID:
    GUILD_IDS.add(GUILD_ID)
for guild_id in os.getenv("GUILD_IDS", "").replace(";", ",").split(","):
    if guild_id.strip().isdigit():
        GUILD_IDS.add(int(guild_id.strip()))
NOME_EXERCITO = os.getenv("NOME_EXERCITO", "Exército Brasileiro RBX")

CANAL_BOAS_VINDAS = os.getenv("CANAL_BOAS_VINDAS", "boas-vindas")
CANAL_LOGS = os.getenv("CANAL_LOGS", "logs")
CATEGORIA_TICKETS = "📋 RECRUTAMENTO"

VERDE = discord.Color.from_str("#009C3B")
AMARELO = discord.Color.from_str("#FFDF00")
AZUL = discord.Color.from_str("#002776")

# Cargos de staff
CARGO_OFICIAL = "Oficial"
CARGO_RECRUTADOR = "Recrutador"
GRUPO_ROBLOX_ID = 708435811
CANAL_VOZ_ORIGEM_PUSH_ID = 1582520941156503683

# Patentes (da mais baixa para a mais alta): (nome, cor)
PATENTES: list[tuple[str, str]] = [
    ("Recruta", "#7f8c8d"),
    ("Soldado", "#95a5a6"),
    ("Cabo", "#27ae60"),
    ("Sargento", "#2ecc71"),
    ("Subtenente", "#1abc9c"),
    ("Tenente", "#3498db"),
    ("Capitão", "#2980b9"),
    ("Major", "#9b59b6"),
    ("Tenente-Coronel", "#8e44ad"),
    ("Coronel", "#e67e22"),
    ("General de Brigada", "#d35400"),
    ("General de Divisão", "#e67e22"),
    ("General de Exército", "#f39c12"),
    ("Marechal", "#f1c40f"),
]
NOMES_PATENTES = [p[0] for p in PATENTES]

# Cargos de ping: chave -> (nome do cargo, emoji, descrição)
PINGS: dict[str, tuple[str, str, str]] = {
    "treino": ("Ping Treino", "🎯", "Avisos de treinamentos"),
    "evento": ("Ping Evento", "🎉", "Eventos e atividades"),
    "guerra": ("Ping Guerra", "⚔️", "Operações e guerras"),
    "recrutamento": ("Ping Recrutamento", "📢", "Abertura de recrutamento"),
    "sorteio": ("Ping Sorteio", "🎁", "Sorteios e prêmios"),
    "anuncio": ("Ping Anúncios", "📰", "Avisos gerais"),
}

STATUS = [
    ("watching", "o quartel 🪖"),
    ("playing", "Roblox 🎮"),
    ("listening", "ordens do Comando"),
    ("watching", "os treinamentos 🎯"),
]

# ──────────────────────────── ARMAZENAMENTO ────────────────────────────
class Store:
    """Persistência simples em JSON."""

    def __init__(self, path: str = "data.json"):
        self.path = Path(path)
        self.data: dict = {"warns": {}, "xp": {}, "roblox": {}, "events": {}}
        if self.path.exists():
            try:
                self.data.update(json.loads(self.path.read_text("utf-8")))
            except json.JSONDecodeError:
                log.warning("data.json corrompido, iniciando vazio.")

    def save(self) -> None:
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), "utf-8")


store = Store()


# ──────────────────────────── HELPERS ────────────────────────────
EMOJI_CADETE_PNG_BASE64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAIAAAACACAYAAADDPmHLAAAEdklEQVR42u3dP4oUQRQG8D6DRrrZChoYKCZmmwmGYmAieAKPIXgIE68gmLiBB/AEBoJewDOsdDDSDLuzVV3vz/e9+gpe6DjM96tX1b0zXcuioaGhMe24e352pU+hYKhepU93ssAFQoELhIIXBIUuDApeEAoG//3zO0GoGPwarHUJAnDwHoFHgVD4RKF7YVDwhKF7YFD4xMFbQVD4gcE/eXMBCUHBG4VrVYIQFD5K4J4gpkEQEXxk6NYYSiPwDB8hdCsMJRHMGHwUhCnDZwp+BAI9AuvwLYO49/S8q7Ig0CKoFL4XhLIILMNHCT4bAg0CxPAtg/eCUAYBUviewXtAsEJAHT5b8BndABIBSviZAKZFoPAnR6DwcREofCG4gm39qNf4bPcK0pYCzf6Ju0CF8H9+ed1cQmAIAGXmRwGIQhAGoEL4rAAgEAjAxF2g0q6fFUAqgr0ArL9QMTuAUwjcAKDMfvRLP4RvFbkgQJn9ApDUBVBmvwCMdwHNfnWBq2ln/98fn3bVtF0Aafa3AtgbsjeO6N8bmHQBJgDRwfdiKAfAu/3feXhWvuCXgczZLwC+XQC+/QtA8jKQvfsXgORlIHvzJwDJy4AATAwA7fJvWwiXe72V+fyBXfsApLt/ApCwD0Cd/Wv9+vqBKvz1/WY/haQEgPWDPC704I9LAAzDR0Zw6v0KgAAIgFX4rQiePX5gEmzL67S8XwEI7ABraIcaDb/1ddQBQABsQxtB0Ps6AgB0FZDRAXQVAHYfIHIPQH8fADl83QkUAgGYfQlgQ0A3+wVAAARAALABsCBAOZNAAASgHgB0BEinkpQFgIoA7VgaARCAOt8JREeAeCiVKQDELrAHwcdXF7cWS/guvw5iA9CLwBoA6rF0tD8M8UZgCQD5XELa3wYy7AsYDqV0AYDeBSIQMJxKOvyQCHYAHhCYjqWlfkKIR/35tu9r5Ou/YzyTuNwzgiwA3FSHoG8qNgAlHxLlCeC2mhJAhWXg/vNH/2sEwOE1pmn/7F1gG7wlgG2Vn/2MXeC6oLwAZEIIe1YwSxc4FZA3gAwIFI+Lj0DQEkwUgCgIKaeGoHWBnkCiAXhDoDoyxhLBnhAyAXhAmPbgqNHwMwFYQZj22DiLD39bL96/bCrr/3cUwZSHR0aFHYmCNvzos4Ozw/ZEoQOki4Q/AoEy/BYAo0sBY/heCEbCdwPg2QVYg/dAADn7PRFkhv/78m0qBLrwLZaCLYKs8NfgjysbwWj4YQCsEGS2fG8AvQiowh9FkL3eXxe+F4IeCFThjyBA2OxFhT+KADr8VgDHCBB2+dEAWhH0hp8OYA8CpMu8iOB7ENCF34uA+To/qgvQhd+DQABsACyoYxRA5fCtACzoQwDGEFCHfwoBYvuP3gSOdIGFbSADyLgMHAGwsA7U9s8EYGEfDLMfFcFSZaCt/5nhtwJYKg0BEADIy7+Mq4DpAMx+9296BAIgAAKgfYDtXxWtqudPr1a1aOBBUPCCoOCFQaELgoIXCAUuEAp8Jiz6FDSmHf8ABZ7bshT/t+QAAAAASUVORK5CYII="
)


def emoji_cadete(guild: discord.Guild | None) -> str:
    emoji = discord.utils.get(guild.emojis, name="ebdp_cadete") if guild else None
    return str(emoji) if emoji else "🎖️"


async def garantir_emoji_cadete(guild: discord.Guild) -> discord.Emoji:
    emoji = discord.utils.get(guild.emojis, name="ebdp_cadete")
    if emoji:
        return emoji

    imagem = base64.b64decode(EMOJI_CADETE_PNG_BASE64)
    return await guild.create_custom_emoji(
        name="ebdp_cadete",
        image=imagem,
        reason="Emoji de cadete do painel de exames",
    )


async def get_or_create_role(guild: discord.Guild, name: str, **kwargs) -> discord.Role:
    role = discord.utils.get(guild.roles, name=name)
    if role is None:
        role = await guild.create_role(name=name, reason="Setup do bot do Exército", **kwargs)
    return role


def patente_do_membro(member: discord.Member) -> int | None:
    """Índice da maior patente que o membro possui."""
    nomes = {r.name for r in member.roles}
    idx = [i for i, n in enumerate(NOMES_PATENTES) if n in nomes]
    return max(idx) if idx else None


async def definir_patente(member: discord.Member, indice: int, motivo: str) -> discord.Role:
    guild = member.guild
    cor, nome = PATENTES[indice][1], PATENTES[indice][0]
    novo = await get_or_create_role(guild, nome, color=discord.Color.from_str(cor), hoist=True)
    antigos = [r for r in member.roles if r.name in NOMES_PATENTES and r != novo]
    if antigos:
        await member.remove_roles(*antigos, reason=motivo)
    await member.add_roles(novo, reason=motivo)
    return novo


def eh_staff(member: discord.abc.User) -> bool:
    if not isinstance(member, discord.Member):
        return False
    if member.guild_permissions.manage_roles or member.guild_permissions.administrator:
        return True
    return any(r.name in (CARGO_OFICIAL, CARGO_RECRUTADOR) for r in member.roles)


async def enviar_log(guild: discord.Guild, titulo: str, descricao: str, cor=AZUL) -> None:
    canal = discord.utils.get(guild.text_channels, name=CANAL_LOGS)
    if canal:
        emb = discord.Embed(title=titulo, description=descricao, color=cor, timestamp=discord.utils.utcnow())
        try:
            await canal.send(embed=emb)
        except discord.HTTPException:
            pass


def nivel_por_xp(xp: int) -> int:
    return int((xp / 50) ** 0.5)


def slug(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")[:20] or "recruta"


async def buscar_roblox(session: aiohttp.ClientSession, nick: str) -> dict | None:
    """Consulta a API pública do Roblox e devolve id, nome e avatar."""
    try:
        async with session.post(
            "https://users.roblox.com/v1/usernames/users",
            json={"usernames": [nick], "excludeBannedUsers": True},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as r:
            if r.status != 200:
                return None
            dados = (await r.json()).get("data", [])
        if not dados:
            return None
        u = dados[0]
        avatar = None
        async with session.get(
            "https://thumbnails.roblox.com/v1/users/avatar-headshot",
            params={"userIds": u["id"], "size": "150x150", "format": "Png"},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as r:
            if r.status == 200:
                av = (await r.json()).get("data", [])
                avatar = av[0].get("imageUrl") if av else None

        grupo = None
        async with session.get(
            f"https://groups.roblox.com/v1/users/{u['id']}/groups/roles",
            timeout=aiohttp.ClientTimeout(total=10),
        ) as r:
            if r.status == 200:
                dados_grupos = (await r.json()).get("data", [])
                grupo = next(
                    (item for item in dados_grupos if item["group"]["id"] == GRUPO_ROBLOX_ID),
                    None,
                )

        return {
            "id": u["id"],
            "name": u["name"],
            "display": u["displayName"],
            "avatar": avatar,
            "group": grupo["group"]["name"] if grupo else None,
            "group_rank": grupo["role"]["name"] if grupo else None,
            "group_rank_id": grupo["role"]["rank"] if grupo else None,
        }
    except (aiohttp.ClientError, TimeoutError):
        return None


# ──────────────────────────── PAINEL DE PINGS ────────────────────────────
class PingView(discord.ui.View):
    """Botões persistentes: clicar liga/desliga o cargo de ping."""

    def __init__(self):
        super().__init__(timeout=None)
        for chave, (nome, emoji, _) in PINGS.items():
            botao = discord.ui.Button(
                label=nome.replace("Ping ", ""),
                emoji=emoji,
                style=discord.ButtonStyle.secondary,
                custom_id=f"ping:{chave}",
            )
            botao.callback = self._fabricar_callback(nome, emoji)
            self.add_item(botao)

    @staticmethod
    def _fabricar_callback(nome_cargo: str, emoji: str):
        async def callback(interaction: discord.Interaction):
            membro = interaction.user
            cargo = await get_or_create_role(interaction.guild, nome_cargo, mentionable=True)
            if cargo in membro.roles:
                await membro.remove_roles(cargo, reason="Painel de ping")
                msg = f"{emoji} Você **deixou** de receber o **{nome_cargo}**."
            else:
                await membro.add_roles(cargo, reason="Painel de ping")
                msg = f"{emoji} Pronto! Agora você receberá o **{nome_cargo}**."
            await interaction.response.send_message(msg, ephemeral=True)

        return callback


class ExameRolesView(discord.ui.View):
    """Botões persistentes para receber ou remover os cargos das divisões."""

    def __init__(self):
        super().__init__(timeout=None)
        divisoes = (
            ("CIE", "🔎"),
            ("ESA", "🎖️"),
            ("EsPCEx", "🎓"),
            ("CIGS", "🌿"),
            ("BIP", "🪂"),
            ("COpEsp", "🗡️"),
        )
        for nome_cargo, emoji in divisoes:
            botao = discord.ui.Button(
                label=nome_cargo,
                emoji=emoji,
                style=discord.ButtonStyle.secondary,
                custom_id=f"exames:{nome_cargo.lower()}",
            )
            botao.callback = self._fabricar_callback(nome_cargo, emoji)
            self.add_item(botao)

    @staticmethod
    def _fabricar_callback(nome_cargo: str, emoji: str):
        async def callback(interaction: discord.Interaction):
            guild = interaction.guild
            membro = interaction.user
            if guild is None or not isinstance(membro, discord.Member):
                return await interaction.response.send_message(
                    "❌ Este botão só pode ser usado dentro do servidor.",
                    ephemeral=True,
                )

            cargo = discord.utils.get(guild.roles, name=nome_cargo)
            if cargo is None:
                return await interaction.response.send_message(
                    f"❌ O cargo **{nome_cargo}** não existe. Peça à equipe para publicar o painel novamente.",
                    ephemeral=True,
                )

            if cargo in membro.roles:
                await membro.remove_roles(cargo, reason="Botão de cargo dos exames")
                resposta = f"{emoji} Você removeu o cargo **{nome_cargo}**."
            else:
                await membro.add_roles(cargo, reason="Botão de cargo dos exames")
                resposta = f"{emoji} Você recebeu o cargo **{nome_cargo}**."
            await interaction.response.send_message(resposta, ephemeral=True)

        return callback


def embed_painel_ping() -> discord.Embed:
    linhas = [f"{e} **{n}** — {d}" for n, e, d in PINGS.values()]
    emb = discord.Embed(
        title="🔔 PAINEL DE PINGS",
        description="Clique nos botões abaixo para **receber** ou **remover** os avisos.\n\n" + "\n".join(linhas),
        color=VERDE,
    )
    emb.set_footer(text=f"{NOME_EXERCITO} • clique de novo para remover")
    return emb


# ──────────────────────────── RECRUTAMENTO ────────────────────────────
class FichaModal(discord.ui.Modal, title="📋 Ficha de Alistamento"):
    nick = discord.ui.TextInput(label="Seu nick no Roblox", max_length=30)
    motivo = discord.ui.TextInput(
        label="Por que quer entrar no Exército?",
        style=discord.TextStyle.paragraph,
        max_length=600,
    )

    async def on_submit(self, interaction: discord.Interaction):
        guild, user = interaction.guild, interaction.user
        # evita ticket duplicado
        for canal in guild.text_channels:
            if canal.topic == f"alistamento:{user.id}":
                return await interaction.response.send_message(
                    f"Você já tem uma ficha aberta: {canal.mention}", ephemeral=True
                )
        await interaction.response.defer(ephemeral=True)

        categoria = discord.utils.get(guild.categories, name=CATEGORIA_TICKETS)
        if categoria is None:
            categoria = await guild.create_category(CATEGORIA_TICKETS)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
        }
        for nome in (CARGO_OFICIAL, CARGO_RECRUTADOR):
            r = discord.utils.get(guild.roles, name=nome)
            if r:
                overwrites[r] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        canal = await guild.create_text_channel(
            f"alistamento-{slug(user.display_name)}",
            category=categoria,
            overwrites=overwrites,
            topic=f"alistamento:{user.id}",
            reason="Novo alistamento",
        )

        info = await buscar_roblox(interaction.client.session, str(self.nick))
        emb = discord.Embed(title="🪖 NOVA FICHA DE ALISTAMENTO", color=AMARELO, timestamp=discord.utils.utcnow())
        emb.add_field(name="Candidato", value=user.mention, inline=True)
        emb.add_field(name="Nick informado", value=f"`{self.nick}`", inline=True)
        if info:
            emb.add_field(
                name="Perfil Roblox ✅",
                value=f"[{info['name']}](https://www.roblox.com/users/{info['id']}/profile)",
                inline=False,
            )
            if info["avatar"]:
                emb.set_thumbnail(url=info["avatar"])
        else:
            emb.add_field(name="Perfil Roblox ⚠️", value="Não encontrei esse usuário no Roblox.", inline=False)
        emb.add_field(name="Motivação", value=str(self.motivo), inline=False)

        await canal.send(content=f"{user.mention} • Aguarde a avaliação dos recrutadores.", embed=emb, view=TicketView())
        await interaction.followup.send(f"✅ Ficha enviada! Acompanhe em {canal.mention}", ephemeral=True)
        await enviar_log(guild, "📋 Novo alistamento", f"{user.mention} abriu {canal.mention}")


class RecrutamentoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Quero me alistar", emoji="🪖", style=discord.ButtonStyle.success, custom_id="recrutar:abrir")
    async def abrir(self, interaction: discord.Interaction, _: discord.ui.Button):
        await interaction.response.send_modal(FichaModal())


class TicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def _candidato(self, interaction: discord.Interaction) -> discord.Member | None:
        topic = interaction.channel.topic or ""
        if not topic.startswith("alistamento:"):
            return None
        return interaction.guild.get_member(int(topic.split(":")[1]))

    async def _checar_staff(self, interaction: discord.Interaction) -> bool:
        if not eh_staff(interaction.user):
            await interaction.response.send_message("❌ Apenas oficiais/recrutadores.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Aceitar", emoji="✅", style=discord.ButtonStyle.success, custom_id="ticket:aceitar")
    async def aceitar(self, interaction: discord.Interaction, _: discord.ui.Button):
        if not await self._checar_staff(interaction):
            return
        alvo = await self._candidato(interaction)
        if alvo is None:
            return await interaction.response.send_message("Candidato não está mais no servidor.", ephemeral=True)
        await definir_patente(alvo, 0, f"Aceito por {interaction.user}")
        await interaction.response.send_message(
            f"{emoji_cadete(interaction.guild)} {alvo.mention} foi **ACEITO** por {interaction.user.mention} "
            "e agora é **Recruta**! "
            "Use `/verificar` para vincular seu Roblox."
        )
        await enviar_log(interaction.guild, "✅ Alistamento aceito", f"{alvo.mention} por {interaction.user.mention}", VERDE)

    @discord.ui.button(label="Recusar", emoji="❌", style=discord.ButtonStyle.danger, custom_id="ticket:recusar")
    async def recusar(self, interaction: discord.Interaction, _: discord.ui.Button):
        if not await self._checar_staff(interaction):
            return
        alvo = await self._candidato(interaction)
        await interaction.response.send_message(
            f"🚫 Ficha de {alvo.mention if alvo else 'candidato'} **recusada** por {interaction.user.mention}."
        )
        await enviar_log(interaction.guild, "❌ Alistamento recusado", f"{alvo} por {interaction.user.mention}", discord.Color.red())

    @discord.ui.button(label="Fechar ticket", emoji="🔒", style=discord.ButtonStyle.secondary, custom_id="ticket:fechar")
    async def fechar(self, interaction: discord.Interaction, _: discord.ui.Button):
        if not await self._checar_staff(interaction):
            return
        await interaction.response.send_message("🔒 Fechando o canal em 5 segundos...")
        await discord.utils.sleep_until(discord.utils.utcnow() + timedelta(seconds=5))
        await interaction.channel.delete(reason=f"Fechado por {interaction.user}")


# ──────────────────────────── TREINOS / EVENTOS ────────────────────────────
def embed_evento(ev: dict) -> discord.Embed:
    emb = discord.Embed(title=f"🎯 {ev['titulo']}", description=ev.get("descricao") or "", color=VERDE)
    emb.add_field(name="🕒 Quando", value=ev["quando"], inline=True)
    emb.add_field(name="👤 Organizador", value=f"<@{ev['autor']}>", inline=True)
    vou = ev["yes"]
    nao = ev["no"]
    emb.add_field(name=f"✅ Vou ({len(vou)})", value="\n".join(f"<@{u}>" for u in vou) or "—", inline=False)
    emb.add_field(name=f"❌ Não vou ({len(nao)})", value="\n".join(f"<@{u}>" for u in nao) or "—", inline=False)
    emb.set_footer(text=NOME_EXERCITO)
    return emb


class EventoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def _marcar(self, interaction: discord.Interaction, lado: str):
        ev = store.data["events"].get(str(interaction.message.id))
        if not ev:
            return await interaction.response.send_message("Evento não encontrado.", ephemeral=True)
        uid = interaction.user.id
        outro = "no" if lado == "yes" else "yes"
        if uid in ev[outro]:
            ev[outro].remove(uid)
        if uid in ev[lado]:
            ev[lado].remove(uid)  # clicar de novo desmarca
        else:
            ev[lado].append(uid)
        store.save()
        await interaction.response.edit_message(embed=embed_evento(ev))

    @discord.ui.button(label="Vou", emoji="✅", style=discord.ButtonStyle.success, custom_id="evt:yes")
    async def vou(self, interaction: discord.Interaction, _: discord.ui.Button):
        await self._marcar(interaction, "yes")

    @discord.ui.button(label="Não vou", emoji="❌", style=discord.ButtonStyle.danger, custom_id="evt:no")
    async def nao_vou(self, interaction: discord.Interaction, _: discord.ui.Button):
        await self._marcar(interaction, "no")


# ──────────────────────────── BOT ────────────────────────────
class ExercitoBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True  # ative "Server Members Intent" no Developer Portal
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents, help_command=None)
        self.session: aiohttp.ClientSession | None = None
        self.xp_cooldown: dict[int, float] = {}
        self.guild_commands_synced: set[int] = set()

    async def setup_hook(self):
        self.session = aiohttp.ClientSession()
        for view in (PingView(), ExameRolesView(), RecrutamentoView(), TicketView(), EventoView()):
            self.add_view(view)
        await self.tree.sync()
        for guild_id in GUILD_IDS:
            guild = discord.Object(id=guild_id)
            self.tree.copy_global_to(guild=guild)
            try:
                commands_synced = await self.tree.sync(guild=guild)
            except discord.Forbidden:
                log.exception(
                    "Sem acesso para sincronizar comandos no servidor %s; "
                    "confira se o bot está instalado nele e se o ID está correto",
                    guild_id,
                )
                continue
            except discord.HTTPException:
                log.exception("Falha HTTP ao sincronizar comandos no servidor %s", guild_id)
                continue
            self.guild_commands_synced.add(guild_id)
            log.info("Sincronizados %d comandos no servidor %s", len(commands_synced), guild_id)
        self.trocar_status.start()

    async def close(self):
        if self.session is not None and not self.session.closed:
            await self.session.close()
        await super().close()

    @tasks.loop(minutes=2)
    async def trocar_status(self):
        tipo, texto = random.choice(STATUS)
        atividade = {
            "watching": discord.ActivityType.watching,
            "playing": discord.ActivityType.playing,
            "listening": discord.ActivityType.listening,
        }[tipo]
        await self.change_presence(activity=discord.Activity(type=atividade, name=texto))

    @trocar_status.before_loop
    async def _antes(self):
        await self.wait_until_ready()

    async def on_ready(self):
        log.info("Online como %s (%s servidores)", self.user, len(self.guilds))
        for guild in self.guilds:
            await self._sincronizar_comandos_servidor(guild)

    async def _sincronizar_comandos_servidor(self, guild: discord.Guild):
        if guild.id in self.guild_commands_synced:
            return
        self.tree.copy_global_to(guild=guild)
        try:
            commands_synced = await self.tree.sync(guild=guild)
        except discord.HTTPException:
            log.exception("Falha ao sincronizar comandos no servidor %s (%s)", guild.name, guild.id)
            return
        self.guild_commands_synced.add(guild.id)
        log.info(
            "Sincronizados %d comandos no servidor %s (%s)",
            len(commands_synced),
            guild.name,
            guild.id,
        )

    async def on_guild_join(self, guild: discord.Guild):
        await self._sincronizar_comandos_servidor(guild)

    async def on_member_join(self, member: discord.Member):
        canal = discord.utils.get(member.guild.text_channels, name=CANAL_BOAS_VINDAS) or member.guild.system_channel
        if canal:
            emb = discord.Embed(
                title="🇧🇷 BEM-VINDO AO QUARTEL!",
                description=(
                    f"Seja bem-vindo(a), {member.mention}!\n\n"
                    "📋 Faça seu alistamento no canal de recrutamento\n"
                    "🔔 Pegue seus pings no painel de avisos\n"
                    "🎮 Use `/verificar` para vincular seu Roblox"
                ),
                color=VERDE,
            )
            emb.set_thumbnail(url=member.display_avatar.url)
            emb.set_footer(text=f"Você é o soldado nº {member.guild.member_count}")
            await canal.send(embed=emb)
        await enviar_log(member.guild, "📥 Entrou", f"{member.mention} ({member})")

    async def on_member_remove(self, member: discord.Member):
        await enviar_log(member.guild, "📤 Saiu", f"{member} ({member.id})", discord.Color.orange())

    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        texto = message.content.strip().lower()
        respostas = {
            "bom dia": "Bom dia, soldado! 🇧🇷",
            "boa tarde": "Boa tarde, soldado! 🪖",
            "boa noite": "Boa noite, soldado! 🌙",
            "salve": "Salve! 🎖️",
            "ajuda": "Use `/` para ver os comandos disponíveis ou procure um recrutador.",
        }
        resposta = respostas.get(texto)
        if resposta:
            await message.reply(resposta, mention_author=False)
        agora = time.time()
        if agora - self.xp_cooldown.get(message.author.id, 0) >= 60:
            self.xp_cooldown[message.author.id] = agora
            uid = str(message.author.id)
            antes = store.data["xp"].get(uid, 0)
            depois = antes + random.randint(5, 15)
            store.data["xp"][uid] = depois
            store.save()
            if nivel_por_xp(depois) > nivel_por_xp(antes):
                await message.channel.send(
                    f"🎖️ {message.author.mention} subiu para o **nível {nivel_por_xp(depois)}**!"
                )
        await self.process_commands(message)


bot = ExercitoBot()


# ──────────────────────────── COMANDOS ────────────────────────────
@bot.tree.command(name="ping", description="Mostra a latência do bot")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(f"🏓 Pong! **{round(bot.latency * 1000)}ms**")


def gerar_template_servidor(tipo: str) -> dict:
    nome = re.sub(r"\s+", " ", tipo).strip()[:60]
    normalizado = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()

    if any(
        palavra in normalizado
        for palavra in (
            "flamengo", "futebol", "soccer", "torcida", "esporte", "sports",
            "corinthians", "palmeiras", "vasco", "botafogo", "santos",
            "gremio", "cruzeiro", "atletico mineiro",
        )
    ):
        emoji, cor = "⚽", "#C8102E"
        foco = "torcida"
        categoria_tema = "⚽ NAÇÃO"
        canais_tema = [
            ("jogos", "⚽-jogos-e-partidas", "text"),
            ("debate", "📊-debate", "text"),
        ]
        regras_tema = (
            "• Respeite torcedores de outros times; rivalidade não justifica ataques pessoais.\n"
            "• Identifique rumores como rumores e não espalhe informações falsas sobre o clube.\n"
            "• Use os canais de jogos e debate para conversar sobre partidas e futebol."
        )
        cargos_tema = [
            ("🔴⚫ Torcedor", "#C8102E"),
            ("⭐ Sócio", "#F1C40F"),
            ("🎟️ Visitante", "#95A5A6"),
        ]
        boas_vindas = f"Este é um espaço comunitário para fãs de **{nome}**. Participe dos debates, acompanhe os jogos e respeite toda a torcida."
    elif any(palavra in normalizado for palavra in ("jogo", "games", "gaming", "gamer", "minecraft", "roblox", "valorant")):
        emoji, cor = "🎮", "#7B2CBF"
        foco = "jogos"
        categoria_tema = "🎮 ÁREA GAMER"
        canais_tema = [
            ("jogos", "🎮-jogos-e-grupos", "text"),
            ("dicas", "💡-dicas-e-clipes", "text"),
        ]
        regras_tema = (
            "• Não use cheats, exploits ou ferramentas para obter vantagem injusta.\n"
            "• Combine partidas nos canais apropriados e respeite o nível e estilo de cada pessoa.\n"
            "• Não compartilhe contas, senhas ou links suspeitos."
        )
        cargos_tema = [
            ("🎮 Jogador", "#7B2CBF"),
            ("🏆 Competitivo", "#F1C40F"),
            ("🕹️ Casual", "#3498DB"),
        ]
        boas_vindas = f"Este é o espaço da comunidade **{nome}**. Encontre jogadores, compartilhe dicas e divirta-se com respeito."
    elif any(palavra in normalizado for palavra in ("estudo", "escola", "curso", "universidade", "aula", "educacao")):
        emoji, cor = "📚", "#2878B5"
        foco = "estudos"
        categoria_tema = "📚 ESPAÇO DE ESTUDOS"
        canais_tema = [
            ("materiais", "📖-materiais-e-duvidas", "text"),
            ("projetos", "🧠-projetos-e-grupos", "text"),
        ]
        regras_tema = (
            "• Ajude com explicações e fontes; não publique respostas para facilitar fraude acadêmica.\n"
            "• Respeite diferentes níveis de conhecimento e mantenha dúvidas no canal adequado.\n"
            "• Não compartilhe dados pessoais, materiais privados ou conteúdo protegido sem autorização."
        )
        cargos_tema = [
            ("📚 Estudante", "#2878B5"),
            ("🧑‍🏫 Mentor", "#27AE60"),
            ("📝 Grupo de estudos", "#8E44AD"),
        ]
        boas_vindas = f"Este é o espaço de **{nome}** para aprender, trocar materiais permitidos e estudar em conjunto."
    else:
        emoji, cor = "🌐", "#2878B5"
        foco = "comunidade"
        categoria_tema = f"{emoji} {nome.upper()[:45]}"
        canais_tema = [
            ("bate-papo", "💬-bate-papo", "text"),
            ("assuntos", "✨-assuntos-e-ideias", "text"),
        ]
        regras_tema = (
            "• Mantenha as conversas respeitosas e apropriadas ao tema da comunidade.\n"
            "• Compartilhe informações com responsabilidade e indique fontes quando necessário.\n"
            "• Não faça spam, divulgação sem autorização ou publique dados pessoais de terceiros."
        )
        cargos_tema = [
            ("🌟 Participante", "#2878B5"),
            ("🎉 Eventos", "#F1C40F"),
            ("💡 Colaborador", "#27AE60"),
        ]
        boas_vindas = f"Este é o espaço da comunidade **{nome}**. Converse, participe das atividades e ajude a manter um ambiente acolhedor."

    return {
        "name": nome,
        "emoji": emoji,
        "color": cor,
        "focus": foco,
        "welcome": boas_vindas,
        "topic_category": categoria_tema,
        "topic_channels": canais_tema,
        "topic_rules": regras_tema,
        "topic_roles": cargos_tema,
    }


@bot.tree.command(name="setup", description="APAGA canais e cargos e cria um servidor personalizado pelo tema")
@app_commands.default_permissions(administrator=True)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(tipo="Tema do servidor, por exemplo Flamengo, Minecraft ou estudos")
async def setup(interaction: discord.Interaction, tipo: str):
    if interaction.guild is None:
        return await interaction.response.send_message("❌ Use este comando dentro de um servidor.", ephemeral=True)
    if not tipo.strip():
        return await interaction.response.send_message("❌ Informe um tema para o servidor.", ephemeral=True)

    g = interaction.guild
    bot_member = g.me
    if bot_member is None:
        return await interaction.response.send_message("❌ Não consegui localizar meu membro neste servidor.", ephemeral=True)
    if not (
        bot_member.guild_permissions.administrator
        or (bot_member.guild_permissions.manage_channels and bot_member.guild_permissions.manage_roles)
    ):
        return await interaction.response.send_message(
            "❌ Preciso das permissões **Gerenciar canais** e **Gerenciar cargos** antes de começar.",
            ephemeral=True,
        )

    roles_forbidden = [
        role for role in g.roles
        if role.id not in (g.default_role.id, bot_member.top_role.id)
        and not role.managed
        and role.position >= bot_member.top_role.position
    ]
    if roles_forbidden:
        nomes = ", ".join(f"`{role.name}`" for role in roles_forbidden[:5])
        return await interaction.response.send_message(
            f"❌ Não comecei o reset: alguns cargos estão acima do meu cargo ({nomes}). "
            "Mova o cargo do bot para cima deles e tente novamente.",
            ephemeral=True,
        )

    await interaction.response.defer(ephemeral=True)
    tema = gerar_template_servidor(tipo)

    interaction.extras["setup_stage"] = "apagando canais e categorias"
    for canal in list(g.channels):
        await canal.delete(reason=f"Reset do servidor para o tema {tema['name']}")

    cargo_bot = bot_member.top_role

    interaction.extras["setup_stage"] = "criando cargos"
    permissoes_admin = discord.Permissions(administrator=True)
    permissoes_moderador = discord.Permissions(
        manage_messages=True,
        moderate_members=True,
        kick_members=True,
    )
    cargos_equipe = [
        ("👑 Dono", "#F1C40F", permissoes_admin),
        ("🛡️ Administrador", "#E74C3C", permissoes_admin),
        ("🔨 Moderador", "#3498DB", permissoes_moderador),
    ]
    for nome, cor in tema["topic_roles"]:
        cargos_equipe.append((nome, cor, discord.Permissions.none()))
    cargos_criados: dict[str, discord.Role] = {}
    for nome, cor, permissoes in cargos_equipe:
        interaction.extras["setup_stage"] = f"criando o cargo {nome}"
        cargos_criados[nome] = await g.create_role(
            name=nome,
            color=discord.Color.from_str(cor),
            permissions=permissoes,
            hoist=True,
            reason=f"Configuração do servidor {tema['name']}",
        )
        log.info("Setup de %s: cargo criado: %s", tema["name"], nome)

    cargo_admin = cargos_criados["🛡️ Administrador"]
    cargo_moderador = cargos_criados["🔨 Moderador"]
    overwrites_equipe = {
        g.default_role: discord.PermissionOverwrite(view_channel=False),
        g.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
    }
    for cargo in (cargo_admin, cargo_moderador):
        overwrites_equipe[cargo] = discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            read_message_history=True,
        )

    interaction.extras["setup_stage"] = "criando categorias e canais"
    estrutura = [
        ("📌 INFORMAÇÕES", [
            ("welcome", "👋-boas-vindas", "text"),
            ("rules", "📜-regras", "text"),
            ("announcements", "📢-anuncios", "text"),
        ], False),
        (tema["topic_category"], [
            *tema["topic_channels"],
            ("chat", "💬-bate-papo", "text"),
        ], False),
        ("🎉 COMUNIDADE", [
            ("media", "📸-midia", "text"),
            ("suggestions", "💡-sugestoes", "text"),
            ("voice", "🔊-voz", "voice"),
        ], False),
        ("🛡️ EQUIPE", [
            ("logs", "📋-logs", "text"),
            ("staff_voice", "🔒-voz-da-equipe", "voice"),
        ], True),
    ]
    canais: dict[str, discord.abc.GuildChannel] = {}
    for nome_categoria, canais_categoria, privada in estrutura:
        interaction.extras["setup_stage"] = f"criando a categoria {nome_categoria}"
        categoria = await g.create_category(
            nome_categoria,
            overwrites=overwrites_equipe if privada else None,
            reason=f"Configuração do servidor {tema['name']}",
        )
        log.info("Setup de %s: categoria criada: %s", tema["name"], nome_categoria)
        for chave, nome_canal, tipo_canal in canais_categoria:
            interaction.extras["setup_stage"] = f"criando o canal {nome_canal}"
            if tipo_canal == "voice":
                canal = await g.create_voice_channel(
                    nome_canal,
                    category=categoria,
                    reason=f"Configuração do servidor {tema['name']}",
                )
            else:
                canal = await g.create_text_channel(
                    nome_canal,
                    category=categoria,
                    reason=f"Configuração do servidor {tema['name']}",
                )
            canais[chave] = canal
            log.info("Setup de %s: canal criado: %s", tema["name"], nome_canal)

    interaction.extras["setup_stage"] = "removendo cargos antigos"
    cargos_preservados = {
        g.default_role.id,
        cargo_bot.id,
        *(cargo.id for cargo in cargos_criados.values()),
    }
    for cargo in sorted(g.roles, key=lambda r: r.position, reverse=True):
        if cargo.id in cargos_preservados or cargo.managed:
            continue
        interaction.extras["setup_stage"] = f"removendo o cargo antigo {cargo.name}"
        await cargo.delete(reason=f"Reset do servidor para o tema {tema['name']}")

    interaction.extras["setup_stage"] = "publicando mensagens e regras"
    cor_embed = discord.Color.from_str(tema["color"])
    await canais["welcome"].send(
        embed=discord.Embed(
            title=f"{tema['emoji']} BEM-VINDO(A) À COMUNIDADE {tema['name'].upper()}!",
            description=(
                f"{tema['welcome']}\n\n"
                f"📜 Leia {canais['rules'].mention} antes de conversar.\n"
                f"📢 Acompanhe {canais['announcements'].mention}.\n"
                f"💬 Apresente-se em {canais['chat'].mention}."
            ),
            color=cor_embed,
        )
    )
    await canais["rules"].send(
        embed=discord.Embed(
            title=f"📜 REGRAS DA COMUNIDADE {tema['name'].upper()}",
            description=(
                f"Estas regras mantêm a comunidade de **{tema['name']}** segura, organizada e agradável. "
                "A equipe pode agir conforme a gravidade e o histórico."
            ),
            color=cor_embed,
        )
        .add_field(
            name="🤝 Respeito e convivência",
            value=(
                "• Trate todos com respeito. Assédio, ameaças, discriminação e ataques pessoais não são permitidos.\n"
                "• Discordâncias são bem-vindas quando expressas sem insultos ou perseguição."
            ),
            inline=False,
        )
        .add_field(
            name="💬 Uso dos canais",
            value=(
                "• Publique cada assunto no canal apropriado.\n"
                "• Evite spam, flood, mensagens repetidas e menções em massa.\n"
                "• Não faça divulgação sem autorização da equipe."
            ),
            inline=False,
        )
        .add_field(
            name=f"{tema['emoji']} Sobre {tema['name']}",
            value=tema["topic_rules"],
            inline=False,
        )
        .add_field(
            name="🔐 Segurança e conteúdo",
            value=(
                "• Não publique dados pessoais seus ou de terceiros, links suspeitos, golpes ou conteúdo ilegal.\n"
                "• Respeite as regras do Discord e os direitos de criadores ao compartilhar conteúdo."
            ),
            inline=False,
        )
        .add_field(
            name="⚖️ Moderação",
            value=(
                "A equipe pode remover conteúdo e aplicar aviso, timeout, expulsão ou banimento, "
                "conforme a situação. Não tente contornar punições; conteste decisões por mensagem privada à equipe."
            ),
            inline=False,
        )
        .set_footer(text=f"{tema['name']} • Comunidade independente"),
    )
    await canais["announcements"].send(
        embed=discord.Embed(
            title=f"📢 AVISOS — {tema['name'].upper()}",
            description=(
                f"Canal de comunicados e novidades sobre {tema['name']}. "
                "Ative as notificações do servidor para acompanhar as publicações."
            ),
            color=cor_embed,
        )
    )
    await canais["suggestions"].send(
        embed=discord.Embed(
            title="💡 Sugestões para a comunidade",
            description="Compartilhe ideias de forma clara e respeitosa. A equipe avaliará as sugestões.",
            color=cor_embed,
        )
    )

    await interaction.followup.send(
        f"✅ Estrutura de **{tema['name']}** criada: cargos, categorias, canais, regras e mensagens. "
        "A configuração usa modelos locais personalizados por tema; nenhum serviço de IA externo foi chamado.",
        ephemeral=True,
    )
    interaction.extras.pop("setup_stage", None)


# ---- painéis ----
painel = app_commands.Group(
    name="painel",
    description="Publica painéis interativos",
    default_permissions=discord.Permissions(manage_guild=True),
)


@painel.command(name="ping", description="Publica o painel de clique para pegar pings")
async def painel_ping(interaction: discord.Interaction):
    for nome, _, _ in PINGS.values():
        await get_or_create_role(interaction.guild, nome, mentionable=True)
    await interaction.channel.send(embed=embed_painel_ping(), view=PingView())
    await interaction.response.send_message("✅ Painel publicado.", ephemeral=True)


@painel.command(name="exames", description="Publica um aviso de exames e marca as divisões")
@app_commands.checks.has_permissions(manage_guild=True)
async def painel_exames(interaction: discord.Interaction):
    await publicar_painel_exames(interaction)


@bot.tree.command(name="exames", description="Publica os cards de exames das divisões")
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
async def exames(interaction: discord.Interaction):
    await publicar_painel_exames(interaction)


async def publicar_painel_exames(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    try:
        emoji = await garantir_emoji_cadete(interaction.guild)
    except discord.Forbidden:
        await interaction.followup.send(
            "❌ Não consegui criar `ebdp_cadete`. Dê ao bot a permissão **Gerenciar expressões** e tente de novo.",
            ephemeral=True,
        )
        return
    except discord.HTTPException as error:
        if error.code == 30008:
            detalhe = "O servidor atingiu o limite de emojis personalizados."
        else:
            detalhe = f"Erro do Discord ao criar o emoji: `{error}`"
        await interaction.followup.send(f"❌ {detalhe}", ephemeral=True)
        return

    divisoes = [
        ("CIE", "🔎", discord.Color.from_str("#1F8A70"), (
            "• Treinamento de inteligência\n"
            "• Análise de dados e coleta de informações\n"
            "• Investigação e segurança"
        )),
        ("ESA", "🎖️", discord.Color.from_str("#2E7D32"), (
            "• Formação completa de sargentos\n"
            "• Treinamento, preparação e liderança\n"
            "• Progressão militar"
        )),
        ("EsPCEx", "🎓", discord.Color.from_str("#3F51B5"), (
            "• Treinamentos militares preparatórios\n"
            "• Sistema de evolução de promoções\n"
            "• Aulas de formação tática estratégica"
        )),
        ("CIGS", "🌿", discord.Color.from_str("#558B2F"), (
            "• Operações especiais na selva\n"
            "• Treinamento intensivo de combate\n"
            "• Sobrevivência e técnicas de guerrilha"
        )),
        ("BIP", "🪂", discord.Color.from_str("#B0BEC5"), (
            "• Treinamento de tropas aeroterrestres\n"
            "• Técnicas de combate e infiltração\n"
            "• Operações de alta mobilidade"
        )),
        ("COpEsp", "🗡️", discord.Color.from_str("#BF360C"), (
            "• Operações especiais\n"
            "• Formações avançadas de combate\n"
            "• Treinamento intenso e missões especiais"
        )),
    ]
    cargos = []
    for nome, _, _, _ in divisoes:
        cargo = await get_or_create_role(
            interaction.guild,
            nome,
            mentionable=True,
            hoist=True,
        )
        if not cargo.mentionable:
            await cargo.edit(mentionable=True, reason="Configuração dos pings de exames")
        cargos.append(cargo)

    introducao = discord.Embed(
        title=f"{emoji} EXAMES DAS DIVISÕES",
        description=(
            "• Patrulhamentos e operações\n"
            "• Controle tático e proteção de áreas militares\n"
            "• Treinamentos militares\n\n"
            "🥇 **Lema Oficial:**\n"
            "“Servir, proteger e manter a ordem.”"
        ),
        color=AMARELO,
    )
    introducao.set_thumbnail(url="https://upload.wikimedia.org/wikipedia/commons/0/05/Flag_of_Brazil.svg")
    introducao.set_footer(text=f"{NOME_EXERCITO} • Convocação de exames")

    cards = []
    for (nome, emoji_divisao, cor, descricao), cargo in zip(divisoes, cargos):
        card = discord.Embed(
            title=f"{emoji_divisao} {nome}",
            description=descricao,
            color=cor,
        )
        card.add_field(
            name="🎖️ Lema Oficial",
            value="Disciplina, preparo e dedicação.",
            inline=False,
        )
        card.add_field(
            name="⚠️ Curso",
            value=f"Interessados devem aguardar a convocação para o cargo {cargo.mention}.",
            inline=False,
        )
        card.set_footer(text=f"{NOME_EXERCITO} • {nome}")
        cards.append(card)

    await interaction.channel.send(
        content=" ".join(cargo.mention for cargo in cargos),
        embed=introducao,
        view=ExameRolesView(),
        allowed_mentions=discord.AllowedMentions(roles=True),
    )
    for inicio in range(0, len(cards), 3):
        await interaction.channel.send(
            embeds=cards[inicio:inicio + 3],
            allowed_mentions=discord.AllowedMentions.none(),
        )
    await interaction.followup.send(
        "✅ Embed publicado e divisões mencionadas. Os botões permitem pegar ou remover cada cargo.",
        ephemeral=True,
    )


DIVISOES_EMBED: dict[str, tuple[str, discord.Color, str, str]] = {
    "CIE": (
        "🔎",
        discord.Color.from_str("#1F8A70"),
        "• Treinamento de inteligência\n• Análise de dados e coleta de informações\n• Investigação e segurança",
        "Liderança, disciplina e análise.",
    ),
    "ESA": (
        "🎖️",
        discord.Color.from_str("#2E7D32"),
        "• Formação completa de sargentos\n• Treinamento, preparação e liderança\n• Progressão militar",
        "Formar líderes prontos para servir.",
    ),
    "EsPCEx": (
        "🎓",
        discord.Color.from_str("#3F51B5"),
        "• Treinamentos militares preparatórios\n• Sistema de evolução de promoções\n• Aulas de formação tática estratégica",
        "Disciplina, estudo e liderança.",
    ),
    "CIGS": (
        "🌿",
        discord.Color.from_str("#558B2F"),
        "• Operações especiais na selva\n• Treinamento intensivo de combate\n• Sobrevivência e técnicas de guerrilha",
        "Silêncio, resistência e precisão.",
    ),
    "BIP": (
        "🪂",
        discord.Color.from_str("#78909C"),
        "• Treinamento de tropas aeroterrestres\n• Técnicas de combate e infiltração\n• Operações de alta mobilidade",
        "Dominar os céus, vencer em terra.",
    ),
    "COpEsp": (
        "🗡️",
        discord.Color.from_str("#BF360C"),
        "• Operações especiais\n• Formações avançadas de combate\n• Treinamento intenso e missões especiais",
        "Silêncio, velocidade e precisão.",
    ),
}


async def publicar_embed_divisao(interaction: discord.Interaction, nome: str) -> None:
    emoji_divisao, cor, descricao, lema = DIVISOES_EMBED[nome]
    await interaction.response.defer(ephemeral=True)

    cargo = await get_or_create_role(
        interaction.guild,
        nome,
        mentionable=True,
        hoist=True,
    )
    if not cargo.mentionable:
        await cargo.edit(mentionable=True, reason=f"Configuração do exame {nome}")

    emb = discord.Embed(
        title=f"{emoji_divisao} {nome}",
        description=(
            f"{descricao}\n\n"
            "## 🎖️ Lema Oficial:\n"
            f"“{lema}”\n\n"
            "## ⚠️ Curso\n"
            f"Interessados devem aguardar a convocação para o cargo {cargo.mention}."
        ),
        color=cor,
    )
    emb.set_footer(text=f"{NOME_EXERCITO} • Convocação de exames")

    await interaction.channel.send(
        content=cargo.mention,
        embed=emb,
        allowed_mentions=discord.AllowedMentions(roles=True),
    )
    await interaction.followup.send(
        f"✅ Embed da divisão **{nome}** publicado.",
        ephemeral=True,
    )


@bot.tree.command(name="cie", description="Publica o embed de exames da CIE")
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
async def cie(interaction: discord.Interaction):
    await publicar_embed_divisao(interaction, "CIE")


@bot.tree.command(name="esa", description="Publica o embed de exames da ESA")
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
async def esa(interaction: discord.Interaction):
    await publicar_embed_divisao(interaction, "ESA")


@bot.tree.command(name="espcex", description="Publica o embed de exames da EsPCEx")
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
async def espcex(interaction: discord.Interaction):
    await publicar_embed_divisao(interaction, "EsPCEx")


@bot.tree.command(name="cigs", description="Publica o embed de exames do CIGS")
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
async def cigs(interaction: discord.Interaction):
    await publicar_embed_divisao(interaction, "CIGS")


@bot.tree.command(name="bip", description="Publica o embed de exames da BIP")
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
async def bip(interaction: discord.Interaction):
    await publicar_embed_divisao(interaction, "BIP")


@bot.tree.command(name="copespecial", description="Publica o embed de exames do COpEsp")
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
async def copespecial(interaction: discord.Interaction):
    await publicar_embed_divisao(interaction, "COpEsp")


@painel.command(name="recrutamento", description="Publica o painel de alistamento")
async def painel_recrutamento(interaction: discord.Interaction):
    emb = discord.Embed(
        title="🪖 ALISTAMENTO — " + NOME_EXERCITO.upper(),
        description=(
            "Quer fazer parte do nosso Exército?\n\n"
            "Clique no botão abaixo, preencha a **ficha** e aguarde a avaliação dos recrutadores."
        ),
        color=VERDE,
    )
    await interaction.channel.send(embed=emb, view=RecrutamentoView())
    await interaction.response.send_message("✅ Painel publicado.", ephemeral=True)


bot.tree.add_command(painel)


# ---- patentes ----
patente = app_commands.Group(
    name="patente",
    description="Gerencia patentes",
    default_permissions=discord.Permissions(manage_roles=True),
)


@patente.command(name="promover", description="Promove um membro à próxima patente")
@app_commands.checks.has_permissions(manage_roles=True)
async def promover(interaction: discord.Interaction, membro: discord.Member, motivo: str = "Mérito"):
    atual = patente_do_membro(membro)
    novo = 0 if atual is None else atual + 1
    if novo >= len(PATENTES):
        return await interaction.response.send_message("Esse militar já é **General**.", ephemeral=True)
    await interaction.response.defer()
    cargo = await definir_patente(membro, novo, motivo)
    emb = discord.Embed(
        title="⭐ PROMOÇÃO",
        description=f"{membro.mention} foi promovido a **{cargo.name}**!\n📝 Motivo: {motivo}",
        color=VERDE,
    )
    emb.set_thumbnail(url=membro.display_avatar.url)
    await interaction.followup.send(embed=emb)
    await enviar_log(interaction.guild, "⭐ Promoção", f"{membro.mention} → {cargo.name} por {interaction.user.mention}", VERDE)


@patente.command(name="rebaixar", description="Rebaixa um membro à patente anterior")
@app_commands.checks.has_permissions(manage_roles=True)
async def rebaixar(interaction: discord.Interaction, membro: discord.Member, motivo: str = "Não informado"):
    atual = patente_do_membro(membro)
    if atual is None or atual == 0:
        return await interaction.response.send_message("Esse militar já está na patente mais baixa.", ephemeral=True)
    await interaction.response.defer()
    cargo = await definir_patente(membro, atual - 1, motivo)
    await interaction.followup.send(
        embed=discord.Embed(
            title="🔻 REBAIXAMENTO",
            description=f"{membro.mention} foi rebaixado a **{cargo.name}**.\n📝 Motivo: {motivo}",
            color=discord.Color.red(),
        )
    )
    await enviar_log(interaction.guild, "🔻 Rebaixamento", f"{membro.mention} → {cargo.name} por {interaction.user.mention}", discord.Color.red())


@patente.command(name="definir", description="Define a patente de um membro diretamente")
@app_commands.checks.has_permissions(manage_roles=True)
@app_commands.choices(patente=[app_commands.Choice(name=n, value=i) for i, n in enumerate(NOMES_PATENTES)])
async def definir(interaction: discord.Interaction, membro: discord.Member, patente: app_commands.Choice[int]):
    await interaction.response.defer()
    cargo = await definir_patente(membro, patente.value, f"Definido por {interaction.user}")
    await interaction.followup.send(f"🎖️ {membro.mention} agora é **{cargo.name}**.")


@patente.command(name="lista", description="Mostra a hierarquia do Exército")
async def lista(interaction: discord.Interaction):
    linhas = [f"`{i + 1:02}` **{n}**" for i, (n, _) in reversed(list(enumerate(PATENTES)))]
    await interaction.response.send_message(
        embed=discord.Embed(title="🎖️ HIERARQUIA", description="\n".join(linhas), color=AMARELO)
    )


bot.tree.add_command(patente)


# ---- treino / evento ----
@bot.tree.command(name="treino", description="Anuncia um treino/evento com botões de presença")
@app_commands.describe(titulo="Nome do treino", quando="Ex.: Hoje às 20h", descricao="Detalhes", pingar="Marcar o Ping Treino?")
@app_commands.checks.has_permissions(manage_messages=True)
async def treino(
    interaction: discord.Interaction,
    titulo: str,
    quando: str,
    descricao: str = "",
    pingar: bool = True,
):
    ev = {"titulo": titulo, "quando": quando, "descricao": descricao, "autor": interaction.user.id, "yes": [], "no": []}
    cargo = discord.utils.get(interaction.guild.roles, name=PINGS["treino"][0])
    await interaction.response.send_message("✅ Treino anunciado.", ephemeral=True)
    msg = await interaction.channel.send(
        content=cargo.mention if (pingar and cargo) else None,
        embed=embed_evento(ev),
        view=EventoView(),
        allowed_mentions=discord.AllowedMentions(roles=True),
    )
    store.data["events"][str(msg.id)] = ev
    store.save()


# ---- roblox ----
@bot.tree.command(name="verificar", description="Vincula seu usuário do Roblox")
@app_commands.describe(nick="Seu nome de usuário no Roblox")
async def verificar(interaction: discord.Interaction, nick: str):
    await interaction.response.defer(ephemeral=True)
    info = await buscar_roblox(bot.session, nick)
    if not info:
        return await interaction.followup.send("❌ Usuário não encontrado no Roblox.")
    if not info["group"]:
        return await interaction.followup.send(
            f"❌ Você não está no grupo Roblox **{GRUPO_ROBLOX_ID}**. "
            "Entre no grupo antes de usar a verificação."
        )

    store.data["roblox"][str(interaction.user.id)] = info["name"]
    store.data.setdefault("roblox_group_rank", {})[str(interaction.user.id)] = info["group_rank"]
    store.save()

    try:
        await interaction.user.edit(nick=info["name"][:32], reason="Verificação Roblox")
    except discord.Forbidden:
        pass

    rank_normalizado = unicodedata.normalize("NFKD", info["group_rank"]).encode("ascii", "ignore").decode().lower()
    rank_normalizado = re.sub(r"[^a-z0-9]+", " ", rank_normalizado).strip()
    patente_grupo = next(
        (
            nome for nome in NOMES_PATENTES
            if unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower().replace(" ", "") == rank_normalizado.replace(" ", "")
        ),
        None,
    )
    if patente_grupo:
        cores = dict(PATENTES)
        cargo = await get_or_create_role(
            interaction.guild,
            patente_grupo,
            color=discord.Color.from_str(cores[patente_grupo]),
            hoist=True,
        )
        antigos = [r for r in interaction.user.roles if r.name in NOMES_PATENTES and r != cargo]
        if antigos:
            await interaction.user.remove_roles(*antigos, reason="Sincronização da patente Roblox")
        await interaction.user.add_roles(cargo, reason="Verificação pelo grupo Roblox")

    emb = discord.Embed(
        title="✅ VERIFICAÇÃO CONCLUÍDA",
        description=(
            f"🎖️ Vinculado a **[{info['name']}](https://www.roblox.com/users/{info['id']}/profile)**\n"
            f"🏰 Grupo: **{info['group']}**\n"
            f"🪖 Patente no Roblox: **{info['group_rank']}**\n"
            f"{'✅ Patente sincronizada com o Discord.' if patente_grupo else '⚠️ Patente no Discord não encontrada; a equipe pode definir manualmente.'}"
        ),
        color=VERDE,
    )
    if info["avatar"]:
        emb.set_thumbnail(url=info["avatar"])
    emb.set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url)
    emb.set_footer(text=f"Grupo Roblox #{GRUPO_ROBLOX_ID} • Verificação oficial")
    await interaction.followup.send(embed=emb)


# ---- perfil / ranking ----
@bot.tree.command(name="perfil", description="Mostra o perfil militar")
async def perfil(interaction: discord.Interaction, membro: discord.Member | None = None):
    membro = membro or interaction.user
    xp = store.data["xp"].get(str(membro.id), 0)
    idx = patente_do_membro(membro)
    emb = discord.Embed(title=f"🪖 {membro.display_name}", color=VERDE)
    emb.set_thumbnail(url=membro.display_avatar.url)
    patente = NOMES_PATENTES[idx] if idx is not None else "Civil"
    if patente == "Recruta":
        patente = f"{emoji_cadete(membro.guild)} {patente}"
    emb.add_field(name="Patente", value=patente, inline=True)
    emb.add_field(name="Nível", value=str(nivel_por_xp(xp)), inline=True)
    emb.add_field(name="XP", value=str(xp), inline=True)
    emb.add_field(name="Roblox", value=store.data["roblox"].get(str(membro.id), "Não vinculado"), inline=False)
    emb.add_field(name="Avisos", value=str(len(store.data["warns"].get(str(membro.id), []))), inline=True)
    await interaction.response.send_message(embed=emb)


@bot.tree.command(name="ranking", description="Top 10 de XP do servidor")
async def ranking(interaction: discord.Interaction):
    top = sorted(store.data["xp"].items(), key=lambda kv: kv[1], reverse=True)[:10]
    medalhas = ["🥇", "🥈", "🥉"] + ["🎖️"] * 7
    linhas = [f"{medalhas[i]} <@{uid}> — **{xp} XP** (nv {nivel_por_xp(xp)})" for i, (uid, xp) in enumerate(top)]
    await interaction.response.send_message(
        embed=discord.Embed(title="🏆 RANKING", description="\n".join(linhas) or "Ninguém ainda.", color=AMARELO)
    )


@bot.tree.command(name="push", description="Move um membro da call de origem para outra call")
@app_commands.default_permissions(administrator=True)
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(membro="Membro que será movido", destino="Canal de voz para onde será movido")
async def push(
    interaction: discord.Interaction,
    membro: discord.Member,
    destino: discord.VoiceChannel,
):
    guild = interaction.guild
    if guild is None:
        return await interaction.response.send_message(
            "❌ Use este comando dentro do servidor.",
            ephemeral=True,
        )
    if destino.guild.id != guild.id:
        return await interaction.response.send_message(
            "❌ O canal de destino precisa estar neste mesmo servidor.",
            ephemeral=True,
        )

    bot_member = guild.me
    if bot_member is None or not bot_member.guild_permissions.move_members:
        return await interaction.response.send_message(
            "❌ Preciso da permissão **Mover membros** para usar este comando.",
            ephemeral=True,
        )

    if membro.voice is None or membro.voice.channel.id != CANAL_VOZ_ORIGEM_PUSH_ID:
        return await interaction.response.send_message(
            "❌ Esse membro precisa estar na call de origem autorizada para ser movido.",
            ephemeral=True,
        )
    if membro.voice.channel.id == destino.id:
        return await interaction.response.send_message(
            f"ℹ️ {membro.mention} já está nesse canal de voz.",
            ephemeral=True,
        )

    try:
        await membro.move_to(destino, reason=f"/push usado por {interaction.user}")
    except discord.Forbidden:
        return await interaction.response.send_message(
            "❌ Não consegui mover o membro. Confira se tenho **Mover membros** e acesso ao canal de destino.",
            ephemeral=True,
        )
    except discord.HTTPException:
        log.exception("Falha ao mover %s com /push para %s", membro.id, destino.id)
        return await interaction.response.send_message(
            "❌ O Discord não conseguiu concluir a mudança de canal.",
            ephemeral=True,
        )

    await interaction.response.send_message(
        f"✅ {membro.mention} foi movido para {destino.mention}.",
        ephemeral=True,
    )


# ---- moderação ----
@bot.tree.command(name="avisar", description="Dá um aviso a um membro")
@app_commands.default_permissions(moderate_members=True)
@app_commands.checks.has_permissions(moderate_members=True)
async def avisar(interaction: discord.Interaction, membro: discord.Member, motivo: str):
    lista_avisos = store.data["warns"].setdefault(str(membro.id), [])
    lista_avisos.append({"motivo": motivo, "por": interaction.user.id, "em": int(time.time())})
    store.save()
    await interaction.response.send_message(
        f"⚠️ {membro.mention} recebeu um aviso (**{len(lista_avisos)}**).\n📝 {motivo}"
    )
    await enviar_log(interaction.guild, "⚠️ Aviso", f"{membro.mention} por {interaction.user.mention}: {motivo}", AMARELO)


@bot.tree.command(name="avisos", description="Lista os avisos de um membro")
@app_commands.default_permissions(moderate_members=True)
@app_commands.checks.has_permissions(moderate_members=True)
async def avisos(interaction: discord.Interaction, membro: discord.Member):
    itens = store.data["warns"].get(str(membro.id), [])
    texto = "\n".join(f"`{i + 1}.` <t:{w['em']}:d> — {w['motivo']}" for i, w in enumerate(itens)) or "Nenhum aviso."
    await interaction.response.send_message(
        embed=discord.Embed(title=f"⚠️ Avisos de {membro.display_name}", description=texto, color=AMARELO),
        ephemeral=True,
    )


@bot.tree.command(name="limparavisos", description="Remove todos os avisos de um membro")
@app_commands.default_permissions(moderate_members=True)
@app_commands.checks.has_permissions(moderate_members=True)
async def limparavisos(interaction: discord.Interaction, membro: discord.Member):
    store.data["warns"].pop(str(membro.id), None)
    store.save()
    await interaction.response.send_message(f"🧹 Avisos de {membro.mention} removidos.")


@bot.tree.command(name="timeout", description="Silencia um membro por X minutos")
@app_commands.default_permissions(moderate_members=True)
@app_commands.checks.has_permissions(moderate_members=True)
async def timeout(interaction: discord.Interaction, membro: discord.Member, minutos: app_commands.Range[int, 1, 40320], motivo: str = "Não informado"):
    await membro.timeout(timedelta(minutes=minutos), reason=motivo)
    await interaction.response.send_message(f"🔇 {membro.mention} silenciado por **{minutos} min**.\n📝 {motivo}")
    await enviar_log(interaction.guild, "🔇 Timeout", f"{membro.mention} ({minutos} min) por {interaction.user.mention}: {motivo}", discord.Color.orange())


@bot.tree.command(name="kick", description="Expulsa um membro")
@app_commands.default_permissions(kick_members=True)
@app_commands.checks.has_permissions(kick_members=True)
async def kick(interaction: discord.Interaction, membro: discord.Member, motivo: str = "Não informado"):
    await membro.kick(reason=motivo)
    await interaction.response.send_message(f"👢 {membro} foi expulso.\n📝 {motivo}")
    await enviar_log(interaction.guild, "👢 Kick", f"{membro} por {interaction.user.mention}: {motivo}", discord.Color.orange())


@bot.tree.command(name="ban", description="Bane um membro")
@app_commands.default_permissions(ban_members=True)
@app_commands.checks.has_permissions(ban_members=True)
async def ban(interaction: discord.Interaction, membro: discord.Member, motivo: str = "Não informado"):
    await membro.ban(reason=motivo, delete_message_days=0)
    await interaction.response.send_message(f"🔨 {membro} foi banido.\n📝 {motivo}")
    await enviar_log(interaction.guild, "🔨 Ban", f"{membro} por {interaction.user.mention}: {motivo}", discord.Color.red())


@bot.tree.command(name="limpar", description="Apaga mensagens do canal")
@app_commands.default_permissions(manage_messages=True)
@app_commands.checks.has_permissions(manage_messages=True)
async def limpar(interaction: discord.Interaction, quantidade: app_commands.Range[int, 1, 100]):
    await interaction.response.defer(ephemeral=True)
    apagadas = await interaction.channel.purge(limit=quantidade)
    await interaction.followup.send(f"🧹 {len(apagadas)} mensagens apagadas.")


# ──────────────────────────── ERROS ────────────────────────────
@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        texto = "❌ Você não tem permissão para usar este comando."
    elif isinstance(error, app_commands.CommandInvokeError):
        original = error.original
        comando = interaction.command.name if interaction.command else "desconhecido"
        log.error(
            "Falha no comando /%s: %s",
            comando,
            original,
            exc_info=(type(original), original, original.__traceback__),
        )
        if comando == "setup":
            etapa = interaction.extras.get("setup_stage", "validação inicial")
            causa = str(original).strip() or type(original).__name__
            texto = (
                f"❌ O setup falhou ao **{etapa}**.\n"
                f"Detalhe: `{causa[:800]}`\n"
                "Se o reset já havia começado, alguns canais ou cargos podem ter sido removidos."
            )
        elif isinstance(original, discord.Forbidden):
            texto = "❌ Não tenho permissão para isso. Coloque o cargo do bot **acima** dos cargos que ele gerencia."
        else:
            texto = "⚠️ Ocorreu um erro inesperado. Consulte o log do bot para ver o detalhe."
    else:
        log.error("Erro no comando: %s", error, exc_info=(type(error), error, error.__traceback__))
        texto = "⚠️ Ocorreu um erro inesperado."
    if interaction.response.is_done():
        await interaction.followup.send(texto, ephemeral=True)
    else:
        await interaction.response.send_message(texto, ephemeral=True)


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("Configure DISCORD_TOKEN nas variáveis do ambiente ou no arquivo .env")
    bot.run(TOKEN)