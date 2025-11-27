import discord
from discord.ext import commands
from discord import app_commands
import random
import json
import os

from dotenv import load_dotenv


# Bot setup
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix='!', intents=intents)

# Data storage
EXCHANGES_FILE = 'exchanges.json'


def load_exchanges():
    if os.path.exists(EXCHANGES_FILE):
        with open(EXCHANGES_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_exchanges(data):
    with open(EXCHANGES_FILE, 'w') as f:
        json.dump(data, f, indent=4)

exchanges = load_exchanges()


@bot.event
async def on_ready():
    print(f'{bot.user} is ready for gift exchanges!')
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} command(s)")
    except Exception as e:
        print(f"Error syncing commands: {e}")


# Create a new gift exchange
@bot.tree.command(name="create_exchange", description="Create a new gift exchange event")
@app_commands.describe(
    name="Name of the gift exchange event",
    budget="Suggested budget (optional)"
)
async def create_exchange(interaction: discord.Interaction, name: str, budget: str = None):
    guild_id = str(interaction.guild_id)
    
    if guild_id not in exchanges:
        exchanges[guild_id] = {}
    
    if name in exchanges[guild_id]:
        await interaction.response.send_message(f"❌ Exchange '{name}' already exists!", ephemeral=True)
        return
    
    exchanges[guild_id][name] = {
        "creator": interaction.user.id,
        "participants": [],
        "assignments": {},
        "budget": budget,
        "status": "open"
    }
    save_exchanges(exchanges)
    
    embed = discord.Embed(
        title=f"🎁 Gift Exchange: {name}",
        description="A new gift exchange has been created!",
        color=discord.Color.green()
    )
    if budget:
        embed.add_field(name="💰 Budget", value=budget, inline=False)
    embed.add_field(name="Status", value="✅ Open for registration", inline=False)
    embed.set_footer(text=f"Use /join_exchange {name} to participate!")
    
    await interaction.response.send_message(embed=embed)

# Join an exchange
@bot.tree.command(name="join_exchange", description="Join a gift exchange")
@app_commands.describe(name="Name of the exchange to join")
async def join_exchange(interaction: discord.Interaction, name: str):
    guild_id = str(interaction.guild_id)
    
    if guild_id not in exchanges or name not in exchanges[guild_id]:
        await interaction.response.send_message(f"❌ Exchange '{name}' doesn't exist!", ephemeral=True)
        return
    
    exchange = exchanges[guild_id][name]
    
    if exchange["status"] != "open":
        await interaction.response.send_message("❌ This exchange is closed!", ephemeral=True)
        return
    
    if interaction.user.id in exchange["participants"]:
        await interaction.response.send_message("❌ You're already in this exchange!", ephemeral=True)
        return
    
    exchange["participants"].append(interaction.user.id)
    save_exchanges(exchanges)
    
    await interaction.response.send_message(
        f"✅ You've joined the '{name}' gift exchange! Total participants: {len(exchange['participants'])}",
        ephemeral=True
    )

# Leave an exchange
@bot.tree.command(name="leave_exchange", description="Leave a gift exchange")
@app_commands.describe(name="Name of the exchange to leave")
async def leave_exchange(interaction: discord.Interaction, name: str):
    guild_id = str(interaction.guild_id)
    
    if guild_id not in exchanges or name not in exchanges[guild_id]:
        await interaction.response.send_message(f"❌ Exchange '{name}' doesn't exist!", ephemeral=True)
        return
    
    exchange = exchanges[guild_id][name]
    
    if exchange["status"] != "open":
        await interaction.response.send_message("❌ Can't leave - exchange is already drawn!", ephemeral=True)
        return
    
    if interaction.user.id not in exchange["participants"]:
        await interaction.response.send_message("❌ You're not in this exchange!", ephemeral=True)
        return
    
    exchange["participants"].remove(interaction.user.id)
    save_exchanges(exchanges)
    
    await interaction.response.send_message(f"✅ You've left the '{name}' exchange.", ephemeral=True)

# Draw names
@bot.tree.command(name="draw_exchange", description="Draw names for the gift exchange")
@app_commands.describe(name="Name of the exchange to draw")
async def draw_exchange(interaction: discord.Interaction, name: str):
    guild_id = str(interaction.guild_id)
    
    if guild_id not in exchanges or name not in exchanges[guild_id]:
        await interaction.response.send_message(f"❌ Exchange '{name}' doesn't exist!", ephemeral=True)
        return
    
    exchange = exchanges[guild_id][name]
    
    if interaction.user.id != exchange["creator"]:
        await interaction.response.send_message("❌ Only the creator can draw names!", ephemeral=True)
        return
    
    if exchange["status"] == "drawn":
        await interaction.response.send_message("❌ Names have already been drawn!", ephemeral=True)
        return
    
    if len(exchange["participants"]) < 3:
        await interaction.response.send_message("❌ Need at least 3 participants!", ephemeral=True)
        return
    
    # Shuffle and assign
    participants = exchange["participants"].copy()
    shuffled = participants.copy()
    random.shuffle(shuffled)
    
    # Ensure no one gets themselves
    valid = False
    attempts = 0
    while not valid and attempts < 100:
        valid = True
        for i, giver in enumerate(participants):
            if giver == shuffled[i]:
                valid = False
                random.shuffle(shuffled)
                break
        attempts += 1
    
    # Create assignments
    assignments = {}
    for i, giver in enumerate(participants):
        receiver = shuffled[i]
        assignments[str(giver)] = receiver
    
    exchange["assignments"] = assignments
    exchange["status"] = "drawn"
    save_exchanges(exchanges)
    
    # Send DMs to participants
    success_count = 0
    for giver_id, receiver_id in assignments.items():
        try:
            giver = await bot.fetch_user(int(giver_id))
            receiver = await bot.fetch_user(receiver_id)
            
            embed = discord.Embed(
                title=f"🎁 Gift Exchange: {name}",
                description=f"You are giving a gift to:",
                color=discord.Color.gold()
            )
            embed.add_field(name="Your recipient is:", value=f"**{receiver.display_name}**", inline=False)
            if exchange["budget"]:
                embed.add_field(name="💰 Budget", value=exchange["budget"], inline=False)
            embed.set_footer(text="Keep this a secret! 🤫")
            
            await giver.send(embed=embed)
            success_count += 1
        except:
            pass
    
    await interaction.response.send_message(
        f"✅ Names drawn! DMs sent to {success_count}/{len(participants)} participants.",
        ephemeral=True
    )


# View exchange info
@bot.tree.command(name="exchange_info", description="View information about a gift exchange")
@app_commands.describe(name="Name of the exchange")
async def exchange_info(interaction: discord.Interaction, name: str):
    guild_id = str(interaction.guild_id)
    
    if guild_id not in exchanges or name not in exchanges[guild_id]:
        await interaction.response.send_message(f"❌ Exchange '{name}' doesn't exist!", ephemeral=True)
        return
    
    exchange = exchanges[guild_id][name]
    
    embed = discord.Embed(
        title=f"🎁 Gift Exchange: {name}",
        color=discord.Color.blue()
    )
    
    creator = await bot.fetch_user(exchange["creator"])
    embed.add_field(name="Created by", value=creator.display_name, inline=True)
    embed.add_field(name="Participants", value=str(len(exchange["participants"])), inline=True)
    
    if exchange["budget"]:
        embed.add_field(name="💰 Budget", value=exchange["budget"], inline=True)
    
    status = "✅ Open" if exchange["status"] == "open" else "🎲 Names Drawn"
    embed.add_field(name="Status", value=status, inline=False)
    
    if exchange["status"] == "open":
        embed.set_footer(text=f"Use /join_exchange {name} to join!")
    
    await interaction.response.send_message(embed=embed)


# List all exchanges
@bot.tree.command(name="list_exchanges", description="List all gift exchanges in this server")
async def list_exchanges(interaction: discord.Interaction):
    guild_id = str(interaction.guild_id)
    
    if guild_id not in exchanges or not exchanges[guild_id]:
        await interaction.response.send_message("❌ No exchanges in this server yet!", ephemeral=True)
        return
    
    embed = discord.Embed(
        title="🎁 Gift Exchanges",
        description="All exchanges in this server:",
        color=discord.Color.purple()
    )
    
    for name, exchange in exchanges[guild_id].items():
        status = "Open ✅" if exchange["status"] == "open" else "Drawn 🎲"
        value = f"Participants: {len(exchange['participants'])} | Status: {status}"
        embed.add_field(name=name, value=value, inline=False)
    
    await interaction.response.send_message(embed=embed)

# Who am I giving to?
@bot.tree.command(name="my_recipient", description="Check who you're giving a gift to")
@app_commands.describe(name="Name of the exchange")
async def my_recipient(interaction: discord.Interaction, name: str):
    guild_id = str(interaction.guild_id)
    
    if guild_id not in exchanges or name not in exchanges[guild_id]:
        await interaction.response.send_message(f"❌ Exchange '{name}' doesn't exist!", ephemeral=True)
        return
    
    exchange = exchanges[guild_id][name]
    
    if exchange["status"] != "drawn":
        await interaction.response.send_message("❌ Names haven't been drawn yet!", ephemeral=True)
        return
    
    user_id = str(interaction.user.id)
    if user_id not in exchange["assignments"]:
        await interaction.response.send_message("❌ You're not in this exchange!", ephemeral=True)
        return
    
    receiver_id = exchange["assignments"][user_id]
    receiver = await bot.fetch_user(receiver_id)
    
    embed = discord.Embed(
        title=f"🎁 Gift Exchange: {name}",
        description=f"You are giving a gift to:",
        color=discord.Color.gold()
    )
    embed.add_field(name="Your recipient is:", value=f"**{receiver.display_name}**", inline=False)
    if exchange["budget"]:
        embed.add_field(name="💰 Budget", value=exchange["budget"], inline=False)
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

# Run the bot
load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN')
print(f"Token loaded: {TOKEN[:20]}..." if TOKEN else "Token is None!")  # Shows first 20 chars
bot.run(TOKEN)
