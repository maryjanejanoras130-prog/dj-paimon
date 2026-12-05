import os
import discord
import asyncio
import yt_dlp
from discord.ext import commands
from flask import Flask
from threading import Thread

app = Flask(__name__)
@app.route('/')
def home():
    return "DJ Paimon is alive!"
def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)
Thread(target=run_web, daemon=True).start()

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
bot = commands.Bot(command_prefix='!', intents=intents)

PLAYLIST = [
    "https://youtu.be/rjhhz1FuGyU?si=OWPW6wkSW-0phMmf",
    "https://youtu.be/bStTwLneQWY?si=mhUpcpS1s5F9yRCt",
    "https://youtu.be/0ZNqBF3M7-8?si=M0byDKiUy0M4Tv6o",
    "https://youtu.be/aowamZ5W8qc?si=m_zMfxz4rbNkwmIt",
    "https://youtu.be/Q5tLkIeGxHo?si=EiQCjYyEVS70yXcn",
    "https://youtu.be/pJ-QoG5GXV8?si=j-7nPnIdYjIHNMxQ",
    "https://youtu.be/XeTve0yJKrM?si=FByd00z-GvDYrsWM",
]

SONG_NAMES = ["Song 1", "Song 2", "Song 3", "Song 4", "Song 5", "Song 6", "Song 7"]
current_index = 0
is_playing_playlist = False

YTDL_OPTS = {'format': 'bestaudio/best', 'noplaylist': True, 'quiet': True, 'no_warnings': True, 'default_search': 'auto', 'source_address': '0.0.0.0'}
FFMPEG_OPTS = {'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5', 'options': '-vn'}

@bot.event
async def on_ready():
    print(f"DJ Paimon online as {bot.user}")
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} commands")
    except Exception as e:
        print(f"Sync failed: {e}")

async def play_next(ctx):
    global current_index, is_playing_playlist
    if not is_playing_playlist:
        return
    vc = ctx.voice_client
    if not vc:
        return
    url = PLAYLIST[current_index]
    name = SONG_NAMES[current_index]
    with yt_dlp.YoutubeDL(YTDL_OPTS) as ydl:
        info = ydl.extract_info(url, download=False)
        audio_url = info['url']
    source = discord.FFmpegPCMAudio(audio_url, **FFMPEG_OPTS)
    def after_play(error):
        global current_index
        if error:
            print(f"Play error: {error}")
        current_index = (current_index + 1) % len(PLAYLIST)
        asyncio.run_coroutine_threadsafe(play_next(ctx), bot.loop)
    vc.play(source, after=after_play)
    await ctx.send(f"Now playing: {name} ({current_index + 1}/7)")

@bot.command(name="join")
async def join_cmd(ctx):
    if ctx.author.voice:
        await ctx.author.voice.channel.connect()
        await ctx.send("DJ Paimon joined the VC!")
    else:
        await ctx.send("Join a VC first!")

@bot.command(name="play")
async def play_cmd(ctx):
    global is_playing_playlist, current_index
    if not ctx.voice_client:
        if ctx.author.voice:
            await ctx.author.voice.channel.connect()
        else:
            await ctx.send("Join a VC first!")
            return
    is_playing_playlist = True
    current_index = 0
    await ctx.send("Starting your 7-song playlist!")
    await play_next(ctx)

@bot.command(name="skip")
async def skip_cmd(ctx):
    vc = ctx.voice_client
    if vc and vc.is_playing():
        vc.stop()
        await ctx.send("Skipped!")
    else:
        await ctx.send("Nothing playing!")

@bot.command(name="stop")
async def stop_cmd(ctx):
    global is_playing_playlist
    is_playing_playlist = False
    vc = ctx.voice_client
    if vc and vc.is_playing():
        vc.stop()
        await ctx.send("Stopped!")

@bot.command(name="leave")
async def leave_cmd(ctx):
    global is_playing_playlist
    is_playing_playlist = False
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        await ctx.send("Bye bye! DJ Paimon out!")

@bot.command(name="playlist")
async def playlist_cmd(ctx):
    msg = "DJ Paimon Playlist:\n"
    for i, name in enumerate(SONG_NAMES):
        msg += f"{i+1}. {name}\n"
    await ctx.send(msg)

@bot.tree.command(name="join", description="DJ Paimon joins your VC")
async def join_slash(interaction: discord.Interaction):
    if interaction.user.voice:
        await interaction.user.voice.channel.connect()
        await interaction.response.send_message("DJ Paimon joined the VC!")
    else:
        await interaction.response.send_message("Join a VC first!")

@bot.tree.command(name="play", description="Play your 7-song playlist")
async def play_slash(interaction: discord.Interaction):
    global is_playing_playlist, current_index
    await interaction.response.defer()
    if not interaction.guild.voice_client:
        if interaction.user.voice:
            await interaction.user.voice.channel.connect()
        else:
            await interaction.followup.send("Join a VC first!")
            return
    is_playing_playlist = True
    current_index = 0
    await interaction.followup.send("Starting your 7-song playlist!")
    class FakeCtx:
        voice_client = interaction.guild.voice_client
        async def send(self, m): await interaction.followup.send(m)
    await play_next(FakeCtx())

@bot.tree.command(name="skip", description="Skip to next song")
async def skip_slash(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if vc and vc.is_playing():
        vc.stop()
        await interaction.response.send_message("Skipped!")
    else:
        await interaction.response.send_message("Nothing playing!")

@bot.tree.command(name="stop", description="Stop music")
async def stop_slash(interaction: discord.Interaction):
    global is_playing_playlist
    is_playing_playlist = False
    vc = interaction.guild.voice_client
    if vc and vc.is_playing():
        vc.stop()
    await interaction.response.send_message("Stopped!")

@bot.tree.command(name="leave", description="DJ Paimon leaves VC")
async def leave_slash(interaction: discord.Interaction):
    global is_playing_playlist
    is_playing_playlist = False
    if interaction.guild.voice_client:
        await interaction.guild.voice_client.disconnect()
    await interaction.response.send_message("Bye bye! DJ Paimon out!")

@bot.tree.command(name="playlist", description="Show the 7 songs")
async def playlist_slash(interaction: discord.Interaction):
    msg = "DJ Paimon Playlist:\n"
    for i, name in enumerate(SONG_NAMES):
        msg += f"{i+1}. {name}\n"
    await interaction.response.send_message(msg)

bot.run(os.environ.get("DISCORD_TOKEN"))
