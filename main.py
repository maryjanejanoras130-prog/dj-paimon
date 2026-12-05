import os
import asyncio
import random
import discord
import yt_dlp
from discord.ext import commands
from flask import Flask
from threading import Thread

# --- Keep Alive for Render ---
app = Flask(__name__)

@app.route('/')
def home():
    return "DJ Paimon is alive!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)

Thread(target=run_web, daemon=True).start()

# --- Bot Setup ---
intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
intents.guilds = True
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

# --- DJ PAIMON PLAYLIST - YOUR 7 REAL SONGS! ---
DJ_PAIMON_PLAYLIST = [
    "https://youtu.be/rjhhz1FuGyU?si=OWPW6wkSW-0phMmf",
    "https://youtu.be/bStTwLneQWY?si=mhUpcpS1s5F9yRCt",
    "https://youtu.be/0ZNqBF3M7-8?si=M0byDKiUy0M4Tv6o",
    "https://youtu.be/aowamZ5W8qc?si=m_zMfxz4rbNkwmIt",
    "https://youtu.be/Q5tLkIeGxHo?si=EiQCjYyEVS70yXcn",
    "https://youtu.be/pJ-QoG5GXV8?si=j-7nPnIdYjIHNMxQ",
    "https://youtu.be/XeTve0yJKrM?si=FByd00z-GvDYrsWM",
]

# --- YTDLP + FFmpeg ---
ytdl_format_options = {
    'format': 'bestaudio/best',
    'restrictfilenames': True,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'ytsearch',
    'source_address': '0.0.0.0',
}
ffmpeg_options = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn',
}
ytdl = yt_dlp.YoutubeDL(ytdl_format_options)

class YTDLSource(discord.PCMVolumeTransformer):
    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get('title')
        self.url = data.get('url')
        self.thumbnail = data.get('thumbnail')

    @classmethod
    async def from_url(cls, url, *, loop=None, stream=True):
        loop = loop or asyncio.get_running_loop()
        data = await loop.run_in_executor(None, lambda: ytdl.extract_info(url, download=not stream))
        if 'entries' in data:
            data = data['entries'][0]
        filename = data['url'] if stream else ytdl.prepare_filename(data)
        return cls(discord.FFmpegPCMAudio(filename, **ffmpeg_options), data=data)

# --- State ---
queues = {}
currents = {}
loops = {}
volumes = {}
is_playing_playlist = False
current_index = 0

def get_queue(gid):
    if gid not in queues:
        queues[gid] = []
    return queues[gid]

async def play_next(ctx):
    global is_playing_playlist, current_index
    gid = ctx.guild.id
    queue = get_queue(gid)
    loop = asyncio.get_running_loop()
    if ctx.voice_client is None:
        return

    if loops.get(gid, False) and currents.get(gid):
        queue.insert(0, currents[gid]['url'])

    if is_playing_playlist:
        if current_index < len(DJ_PAIMON_PLAYLIST):
            song = DJ_PAIMON_PLAYLIST[current_index]
            current_index += 1
            try:
                player = await YTDLSource.from_url(song, stream=True)
                player.volume = volumes.get(gid, 0.5)
                currents[gid] = {'title': player.title, 'url': song, 'thumbnail': player.thumbnail}
                ctx.voice_client.play(player, after=lambda e, loop=loop: asyncio.run_coroutine_threadsafe(play_next(ctx), loop))
                await ctx.send(f"🎵 DJ Paimon playing ({current_index}/7): **{player.title}**")
                return
            except Exception as e:
                await ctx.send(f"Couldn't play that one: {e}")
                await play_next(ctx)
                return
        else:
            is_playing_playlist = False
            await ctx.send("DJ Paimon playlist finished! ❤️")

    if len(queue) == 0:
        currents[gid] = None
        await ctx.send("Queue finished! Paimon snack break~ 🍕")
        return

    url = queue.pop(0)
    try:
        player = await YTDLSource.from_url(url, stream=True)
        player.volume = volumes.get(gid, 0.5)
        currents[gid] = {'title': player.title, 'url': url, 'thumbnail': player.thumbnail}
        ctx.voice_client.play(player, after=lambda e, loop=loop: asyncio.run_coroutine_threadsafe(play_next(ctx), loop))
        await ctx.send(f"🎵 Now playing: **{player.title}**")
    except Exception as e:
        await ctx.send(f"Oops: {e}")
        await play_next(ctx)

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.listening, name="!play | !paimon"))

@bot.command(name="join")
async def join_cmd(ctx):
        member = await ctx.guild.fetch_member(ctx.author.id)
    if not member.voice:
        await ctx.send("Join a VC first!")
        return
    channel = member.voice.channel
    if ctx.voice_client:
        await ctx.voice_client.move_to(channel)
    else:
        await channel.connect()
    await ctx.send("DJ Paimon joined! 🎶")

@bot.command(name="play")
async def play_cmd(ctx, *, search=None):
    global is_playing_playlist, current_index
    loop = asyncio.get_running_loop()
    if not ctx.voice_client:
        if ctx.author.voice:
            await ctx.author.voice.channel.connect()
        else:
            await ctx.send("Join a VC first!")
            return

    if search is None or search.lower() in ["paimon", "djpaimon", "dj paimon", "playlist"]:
        # FIXED: Stop current song first so it doesn't crash with "Already playing"
        if ctx.voice_client.is_playing():
            ctx.voice_client.stop()
        is_playing_playlist = True
        current_index = 0
        await ctx.send("Starting your DJ Paimon playlist! ❤️")
        await play_next(ctx)
        return

    is_playing_playlist = False

    queue = get_queue(ctx.guild.id)
    if ctx.voice_client.is_playing() or ctx.voice_client.is_paused():
        queue.append(search)
        await ctx.send(f"Added to queue: **{search}**")
        return

    await ctx.send(f"🔍 Searching: **{search}**...")
    try:
        player = await YTDLSource.from_url(search, stream=True)
        player.volume = volumes.get(ctx.guild.id, 0.5)
        currents[ctx.guild.id] = {'title': player.title, 'url': search, 'thumbnail': player.thumbnail}
        ctx.voice_client.play(player, after=lambda e, loop=loop: asyncio.run_coroutine_threadsafe(play_next(ctx), loop))
        await ctx.send(f"🎵 Now playing: **{player.title}**")
    except Exception as e:
        await ctx.send(f"Couldn't find it: {e}")

@bot.command(name="paimon", aliases=["djpaimon", "playlist", "dj"])
async def paimon_cmd(ctx):
    await play_cmd.callback(ctx, search="paimon")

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
    get_queue(ctx.guild.id).clear()
    loops[ctx.guild.id] = False
    currents[ctx.guild.id] = None
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        await ctx.send("DJ Paimon left! Bye~ 👋")
    else:
        await ctx.send("Not in voice!")

@bot.command(name="leave")
async def leave_cmd(ctx):
    await stop_cmd.callback(ctx)

@bot.command(name="pause")
async def pause_cmd(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.pause()
        await ctx.send("⏸️ Paused!")

@bot.command(name="resume")
async def resume_cmd(ctx):
    if ctx.voice_client and ctx.voice_client.is_paused():
        ctx.voice_client.resume()
        await ctx.send("▶️ Resumed!")

@bot.command(name="queue")
async def queue_cmd(ctx):
    queue = get_queue(ctx.guild.id)
    current = currents.get(ctx.guild.id)
    text = ""
    if current:
        text += f"**Now Playing:** {current['title']}\n\n"
    if len(queue) == 0:
        text += "Queue is empty!"
    else:
        text += "**Up Next:**\n"
        for i, song in enumerate(queue, 1):
            text += f"{i}. {song}\n"
    await ctx.send(text)

@bot.command(name="nowplaying", aliases=["np"])
async def np_cmd(ctx):
    current = currents.get(ctx.guild.id)
    if not current:
        await ctx.send("Nothing playing!")
        return
    await ctx.send(f"🎵 Now Playing: **{current['title']}** | Loop: {'ON' if loops.get(ctx.guild.id) else 'OFF'} | Vol: {int(volumes.get(ctx.guild.id, 0.5)*100)}%")

@bot.command(name="loop")
async def loop_cmd(ctx):
    gid = ctx.guild.id
    loops[gid] = not loops.get(gid, False)
    await ctx.send(f"🔁 Loop {'ON' if loops[gid] else 'OFF'}")

@bot.command(name="volume", aliases=["vol"])
async def volume_cmd(ctx, vol: int = None):
    if vol is None:
        await ctx.send(f"Volume: {int(volumes.get(ctx.guild.id, 0.5)*100)}%")
        return
    if vol < 0 or vol > 100:
        await ctx.send("0-100 only!")
        return
    volumes[ctx.guild.id] = vol / 100
    if ctx.voice_client and ctx.voice_client.source:
        ctx.voice_client.source.volume = vol / 100
    await ctx.send(f"🔊 Volume: {vol}%")

@bot.command(name="shuffle")
async def shuffle_cmd(ctx):
    queue = get_queue(ctx.guild.id)
    if len(queue) < 2:
        await ctx.send("Need 2+ songs!")
        return
    random.shuffle(queue)
    await ctx.send("🔀 Shuffled!")

@bot.command(name="clear")
async def clear_cmd(ctx):
    get_queue(ctx.guild.id).clear()
    await ctx.send("🧹 Cleared!")

@bot.command(name="hello")
async def hello_cmd(ctx):
    await ctx.send("Hi hi! Use `!play <song>` or `!paimon` for your DJ Paimon playlist!")

bot.run(os.environ.get("DISCORD_TOKEN"))
