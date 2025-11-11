import discord
from discord.ext import commands, tasks
from spotipy import Spotify
from spotipy.oauth2 import SpotifyClientCredentials
import json
import os
from datetime import datetime, timedelta
import asyncio
from yt_dlp import YoutubeDL
import yt_dlp
import aiohttp

intents = discord.Intents.all()
bot = commands.Bot("!", intents=intents)

# Iniciar o bot.
@bot.event
async def on_ready():
    print("BOT INICIALIZADO COM SUCESSO")

# Mostra no chat específico quando um novo membro entra no servidor.
@bot.event
async def on_member_join(membro:discord.Member):
    canal = bot.get_channel(1394714269190455353)
    await canal.send(f"{membro.mention} *entrou no servidor!* **Seja Bem-Vindo(a) ☀️!**")

# Ajuda com Comandos
@bot.command()
async def ajuda(ctx:commands.Context):
    canal = ctx.guild.get_channel(1395374276223307883)

    embed = discord.Embed(
        title='📘 Comandos RS Bot',
        description='Lista de comandos disponíveis:',
        color=0x8B0000
    )

    embed.add_field(name="\u200b", value="\u200b", inline=False) # linha em branco
    embed.add_field(name="💠**Comandos de Níveis ⤵︎**", value="", inline=False)
    embed.add_field(name="📊 !top", value="Mostra o top 10 por níveis", inline=False)
    embed.add_field(name="📈 !xp", value="Mostra seu nível e seu XP", inline=False)
    embed.add_field(name="📜 !ranks", value="Sistema de Ranks por níveis", inline=False)
    embed.add_field(name="\u200b", value="\u200b", inline=False) # linha em branco
    embed.add_field(name="🔕**Comandos de AFK ⤵︎**", value="", inline=False)
    embed.add_field(name="💤 !afk", value="Avisa que você está AFK", inline=False)
    embed.add_field(name="\u200b", value="\u200b", inline=False) # linha em branco
    embed.add_field(name="🎧**Comandos de Músicas ⤵︎**", value="", inline=False)
    embed.add_field(name="🎵 !play <música/artista>", value="Tocar uma música", inline=True)
    embed.add_field(name="⏸️ !pause", value="Pausar a música", inline=True)
    embed.add_field(name="▶️ !resume", value="Retomar a música", inline=True)
    embed.add_field(name="📄 !queue", value="Mostrar a fila de reprodução", inline=True)
    embed.add_field(name="⏹️ !skip", value="Passa para a próxima música", inline=True)
    embed.add_field(name="👋 !leave", value="Remover o bot da call", inline=True)
    embed.add_field(name="\u200b", value="\u200b", inline=False) #linha em branco
    embed.add_field(name='💡 Sugestões', value=f'Envie sugestões para o bot em {canal.mention}', inline=False)
    embed.set_footer(text='Por: geladoo')

    await ctx.send(embed=embed)

# Comando inexistente
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        await ctx.send(f'❌ O comando *{ctx.message.content}* não existe. Use !ajuda para ver os comandos disponíveis!')
    else:
        raise error

# Para deletar uma quantidade específica de mensagens.
@bot.command()
@commands.has_permissions(manage_messages=True)
async def limpar(ctx, quantidade: int):
    await ctx.channel.purge(limit=quantidade+1)
    confirmaçao = await ctx.send(f"🧹 {quantidade} mensagens apagadas!", delete_after=5)

# Avisa pessoas sem permissão ao usar o comando !limpar, também avisa quando errar o comando, a maneira correta de executá-lo.
@limpar.error
async def limpar_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Você não tem permissão para apagar mensagens.", delete_after=5)
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("❗Use o comando assim: '!limpar <quantidade>'", delete_after=5)

# Comando que avisa quando o membro estiver AFK e quiser mostrar para os outros que está AFK.
@bot.command()
async def afk(ctx:commands.Context):
    nome = ctx.author.name
    await ctx.send(f"{nome} está **AFK**!")
    await ctx.message.delete()

# Spotify
# Autenticação Spotify
sp = Spotify(auth_manager=SpotifyClientCredentials(
    client_id="f15bcc34d5d5424d868973ff0ec27dbd",
    client_secret="8a37cbfbcb634affb7a67e6fad9f7ec9"
))

ffmpeg_opts = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn'
}

# Fila de músicas por servidor
music_queues = {}

def get_queue(guild_id):
    return music_queues.setdefault(guild_id, [])

def play_next(ctx):
    queue = get_queue(ctx.guild.id)
    if queue:
        url, title = queue.pop(0)
        vc = ctx.voice_client
        def after_playing(error):
            if error:
                print(f'Erro ao tocar: {error}')
            bot.loop.call_sool_threadsafe(play_next, ctx)

        vc.play(discord.FFmpegPCMAudio(url, **ffmpeg_opts), after=after_playing)

        bot.loop.create_task(ctx.send(f'▶️ Tocando agora: **{title}**'))
    else:
        # Se a fila acabar, o bot sai do canal
        coro = ctx.voice_client.disconnect()
        bot.loop.create_task(coro)
        bot.loop.create_task(ctx.send('📭 Fila finalizada. Saindo da call!'))

# Comando para tocar as músicas
@bot.command()
async def play(ctx, *, entrada):
    if not ctx.author.voice:
        return await ctx.send('🎧 Você precisa estar em um canal de voz primeiro.')
    
    voice_channel = ctx.author.voice.channel
    vc = ctx.voice_client or await voice_channel.connect()

    # Verifica se é link do Spotify
    if 'open.spotify.com/track/' in entrada:
        try:
            track = sp.track(entrada)
            name = track['name']
            artist = track['artists'][0]['name']
            search_query = f'{name} {artist}'
        except Exception as e:
            return await ctx.send(f'Erro ao buscar música no Spotify: {e}')
        
    # Verifica se é uma playlist do Spotify
    elif 'open.spotify.com/playlist/' in entrada:
        try:
            playlist = sp.playlist(entrada)
            total = len(playlist['track']['items'])
            await ctx.send(f'🎵 Adicionando {total} músicas da playlist na fila...')

            for item in playlist['tracks']['items']:
                track = item['track']
                name = track['name']
                artist = track['artists'][0]['name']
                search_query = f'{name} {artist}'

                with yt_dlp.YoutubeDL({'format': 'bestaudio'}) as ydl:
                    info = ydl.extract_info(f'ytsearch:{search_query}', download=False)['entries'][0]
                    url = info['url']
                    get_queue(ctx.guild_id).append((url, f'{name} - {artist}'))

            if not vc.is_playing():
                play_next(ctx)
            return
        except Exception as e:
            return await ctx.send(f'Erro ao carregar playlist: {e}')      
    # Se for texto: busca direta no youtube
    else:
        search_query = entrada  
    
    # Buscar no Youtube com yt-dlp
    try:
        with yt_dlp.YoutubeDL({'format': 'bestaudio'}) as ydl:
            search = ydl.extract_info(f'ytsearch:{search_query}', download=False)
            entries = search.get('entries')
            if not entries:
                return await ctx.send(f'❌ Nenhum resultado encontrado no YouTube para: {search_query}')
            info = entries[0]
            url = info['url']
            title = info['title']

        get_queue(ctx.guild.id).append((url, title))

        if not vc.is_playing():
            play_next(ctx)
        else:
            await ctx.send(f'🎵 Adicionado à fila: **{title}**')
    except Exception as e:
        await ctx.send(f'❌ Erro ao buscar ou tocar a música: {e}')

# Comando Pause, Skip, Resume, Queue

# Comando !skip
@bot.command()
async def skip(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.stop()
        await ctx.send('⏭️ Música pulada.')
    else:
        await ctx.send('❌ Nenhuma música está tocando.')

# Comando !pause
@bot.command()
async def pause(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.pause()
        await ctx.send("⏸️ Música pausada.")
    else:
        await ctx.send("❌ Nenhuma música está tocando.")

# Comando !resume
@bot.command()
async def resume(ctx):
    if ctx.voice_client and ctx.voice_client.is_paused():
        ctx.voice_client.resume()
        await ctx.send("▶️ Música retomada.")
    else:
        await ctx.send("❌ Nenhuma música está pausada.")

# Comando !queue (Fila)
@bot.command()
async def queue(ctx):
    queue = get_queue(ctx.guild.id)
    if not queue:
        return await ctx.send('📭 A fila está vazia.')
    embed = discord.Embed(title="🎶 Fila de Músicas", color=discord.Color.blue())
    for i, (url, title) in enumerate(queue, start=1):
        embed.add_field(name=f'{i}.', value=title, inline=False)
    await ctx.send(embed=embed)
    
# Comando !leave
@bot.command()
async def leave(ctx):
    voice_client = ctx.voice_client

    # Se o bot não estiver em call
    if not voice_client or not voice_client.is_connected():
        return await ctx.send('❌ Não estou na call!')
    
    # Verifica se o autor está no mesmo canal que o bot
    if ctx.author.voice and ctx.author.voice.channel == voice_client.channel:
        await voice_client.disconnect()
        music_queues[ctx.guild.id] = [] # limpa a fila
        await ctx.send('👋 Saí da call e limpei a fila.')
    else:
        await ctx.send('❌ Você precisa estar no **mesmo canal de voz que eu** para me remover.')

# ================================= SISTEMA DE RANKS E NÍVEIS POR VOZ E TEXTO =================================
intents.message_content = True
intents.voice_states = True
intents.members = True

XP_DADOS = 'xp.json'
VOICE_SESSIONS_FILE = 'voice_sessions.json'
XP_POR_SEGUNDO = 0.5 #xp ganho por segundo
CHECK_INTERVAL = 5 #A cada quantos segundos o XP será atualizado

# Carregar dados do JSON
if os.path.exists(XP_DADOS):
    with open(XP_DADOS, 'r') as f:
        xp_data = json.load(f)
else:
    xp_data = {}

# Cooldown para evitar spam
cooldowns = {}

# Salvar XP no arquivo
def save_data():
    with open(XP_DADOS, 'w') as f:
        json.dump(xp_data, f,indent=4)

# Adicionar XP e verificar se subiu de nível
def add_xp(user_id, amount):
    user_id = str(user_id)
    if user_id not in xp_data:
        xp_data[user_id] = {'xp': 0, 'level': 1}

    xp_data[user_id]['xp'] += amount
    xp = xp_data[user_id]['xp']
    level = xp_data[user_id]['level']

    #Fórmula de XP + Rápido e Progressiva
    xp_necessario = 4 * level + 50
    
    if xp >= xp_necessario:
        xp_data[user_id]['level'] += 1
        xp_data[user_id]['xp'] = 0
        return True # Subiu de nível
    return False

# Canais de Voz
if os.path.exists(VOICE_SESSIONS_FILE):
    with open(VOICE_SESSIONS_FILE, 'r') as f:
        voice_times = {k: datetime.fromisoformat(v) for k, v in json.load(f).items()}
else:
    voice_times = {}

def save_voice_sessions():
    with open(VOICE_SESSIONS_FILE, 'w') as f:
        json.dump({k: v.isoformat() for k, v in voice_times.items()}, f, indent=4)
        
@bot.event
async def on_ready():
    print(f'Bot conectado como {bot.user}')

    # Verifica quem está em call ao ligar o bot
    usuarios_em_call = set()
    for guild in bot.guilds:
        for channel in guild.voice_channels:
            for member in channel.members:
                if not member.bot:
                    user_id = str(member.id)
                    usuarios_em_call.add(user_id)
                    if user_id not in voice_times:
                        voice_times[user_id] = datetime.utcnow()
    
    # Remove quem estava salvo mas saiu da call enquanto o bot estava offline
    for user_id in list(voice_times.keys()):
        if user_id not in usuarios_em_call:
            voice_times.pop(user_id)

    save_voice_sessions()        
    track_voice_xp.start()

@bot.event
async def on_voice_state_update(member, before, after):
    user_id = str(member.id)

    if member.bot:
        return

    if before.channel is None and after.channel is not None:
        voice_times[user_id] = datetime.utcnow()
        save_voice_sessions()
    elif before.channel is not None and after.channel is None:
        voice_times.pop(user_id, None)
        save_voice_sessions()

RANK_LEVELS = [50, 100, 150, 200, 300, 400, 500, 600, 700, 800, 900, 1000] # Níveis que ganham rank
@tasks.loop(seconds=CHECK_INTERVAL)
async def track_voice_xp():
    now = datetime.utcnow()
    updated_users = []

    for user_id, joined_at in list(voice_times.items()):
        duration = (now - joined_at).total_seconds()

        # Evita dar XP imediato ao religar
        if duration < 5:
            continue

        xp_ganho = int(duration * XP_POR_SEGUNDO)
        leveled_up = add_xp(user_id, xp_ganho)
        voice_times[user_id] = now # Reinicia o contador
        if leveled_up:
            level = xp_data.get(user_id, {}).get('level', '???')
            member = await bot.fetch_user(int(user_id))
            channel = bot.get_channel(1395361788463419442)
            if channel:
                await channel.send(f'🎉 {member.mention} subiu para o nível {level} por tempo em call!') # Avisa quando alguém sobe nível

                if isinstance(level, int) and level in RANK_LEVELS:
                    await channel.send(f'🏅 {member.mention} atingiu o nível {level}, parabéns! Solicite seu novo Rank!') # Avisa para solicitar o rank
        updated_users.append(user_id)

    if updated_users:
        save_data()
        save_voice_sessions()

# Evento de mensagem
@bot.event
async def on_message(message):
    if message.author.bot:
        return
    
    user_id = str(message.author.id)
    now = datetime.utcnow()

    # Coodldown de 10 segundos
    if user_id in cooldowns:
        last = cooldowns[user_id]
        if (now - last).total_seconds() < 10:
            await bot.process_commands(message)
            return
    
    cooldowns[user_id] = now

    leveled_up = add_xp(user_id, 10)
    if leveled_up:
        channel= bot.get_channel(1395361788463419441)
        level = xp_data[user_id]['level']
        await channel.send(f'🎉 {message.author.mention} subiu para o nível {level} por mensagens!')

    save_data()
    await bot.process_commands(message)

# Comando !nível
@bot.command()
async def xp(ctx, member: discord.Member = None):
    member = member or ctx.author
    user_id = str(member.id)
    if user_id not in xp_data:
        await ctx.send(f'{member.mention} ainda não tem XP.')
        return
    level = xp_data[user_id]['level']
    xp = xp_data[user_id]['xp']
    await ctx.send(f'{member.mention} está no nível {level} com {xp} XP.')

# Comando !top
@bot.command()
async def top(ctx):
    if not xp_data:
        await ctx.send('Ainda não há usuários com XP.')
        return
    
    sorted_users = sorted(
        xp_data.items(),
        key=lambda x: (x[1]['level'], x[1]['xp']),
        reverse = True
    )[:10]

    embed = discord.Embed(title='🏆 Ranking de Níveis', color=discord.Color.gold())

    for i, (user_id, data) in enumerate(sorted_users, start=1):
        try:
            member = await ctx.guild.fetch_member(int(user_id))
            name = member.display_name
        except:
            name = f'Usuário desconhecido ({user_id})'

        embed.add_field(
            name = f'{i}. {name}',
            value=f"Nível {data['level']} - {data['xp']} XP",
            inline=False
        )
    await ctx.send(embed=embed)

@bot.command()
async def ranks(ctx):
    embed = discord.Embed(
        title="📜 **Sistema de Níveis**",
        description="Confira os ranks conquistados por nível:",
        color=0x6A0DAD  # Roxo Arcano
    )

    embed.add_field(name="🪶 Desperto", value="Nível 1", inline=False)
    embed.add_field(name="🧭 Viajante", value="Nível 50", inline=False)
    embed.add_field(name="🔍 Explorador", value="Nível 100", inline=False)
    embed.add_field(name="🪄 Discípulo das Runas", value="Nível 150", inline=False)
    embed.add_field(name="🛡️ Sentinela", value="Nível 200", inline=False)
    embed.add_field(name="🔮 Arcano", value="Nível 300", inline=False)
    embed.add_field(name="💫 Guardião da Luz", value="Nível 400", inline=False)
    embed.add_field(name="⏳ Guardião do Tempo", value="Nível 500", inline=False)
    embed.add_field(name="🧬 Condutor da Vida", value="Nível 600", inline=False)
    embed.add_field(name="🪦 Arauto do Fim", value="Nível 700", inline=False)
    embed.add_field(name="🌌 Celestial", value="Nível 800", inline=False)
    embed.add_field(name="🌀 Eco do Infinito", value="Nível 900", inline=False)
    embed.add_field(name="👁️‍🗨️ Entidade Eterna", value="Nível 1000", inline=False)

    await ctx.send(embed=embed)

# Comando para mostrar a próxima corrida da F1
@bot.command()
async def proxima_corrida(ctx):
    # URL da API pública da F1 (Ergast API)
    url = "https://f1api.dev/api/current"
        
    #Abre uma sessão HTTP assíncrona
    async with aiohttp.ClientSession() as session:
        #Faz uma requisição GET à API
        async with session.get(url) as resp:
        # Converte a resposta para JSON
            data = await resp.json()

    # Estrutura esperada: 'meetings' é lista de GP
    meetings = data.get('meetings') or data.get('data')
    if not meetings:
        return await ctx.send('❌ Não foi possível obter dados da próxima corrida.')
    
    #Encontrar o primeiro que ainda não aconteceu
    next_gp = next((m for m in meetings if not m.get('past')), None)
    if not next_gp:
        return await ctx.send('❌ Nenhuma corrida futura encontrada.')
    
    nome = next_gp('name')
    location = next_gp.get('location') or {}
    circuit = location.get('name')
    pais = location.get('country')
    # Pode ter vários horários, tentar pegar o principal
    sessions = next_gp.get('sessions', {})
    date = sessions.get('race', {}).get('startTime') or next_gp.get('date')

    embed = discord.Embed(title='🏁 Próxima corrida de F1', color=discord.Color.red())
    embed.add_field(name='🏎️ Nome', value=nome, inline=False)
    embed.add_field('📍 Local', value=f'{circuit}, {pais}', inline=False)
    embed.add_field('📅 Data / Hhora (UTC)', value=data, inline=False)

    # Envia o embed no canal do comando
    await ctx.send(embed=embed)

        


bot.run("MTM5NDU3MjYxMDA5MTg3NjQ0NA.G3eWVy.JVtxnlO2kdiHGZYSf90zkQdlsDesBjTWLETQCY")
