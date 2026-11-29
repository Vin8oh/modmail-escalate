
import discord
from discord.ext import commands

from core import checks
from core.models import PermissionLevel


class Escalate(commands.Cog):
    """Department-based ModMail ticket escalation."""

    DEPARTMENTS = {
        "team leaders": {
            "role_id": 1516936615568736306,
            "category_id": 1510067667112034556,
        },
        "management": {
            "role_id": 1509339891052449864,
            "category_id": 1509682723621437600,
        },
        "executives": {
            "role_id": 1509342845432102923,
            "category_id": 1509653753710641294,
        },
    }

    def __init__(self, bot):
        self.bot = bot
        self.coll = bot.api.get_plugin_partition(self)

    @commands.command(name="escalate")
    @checks.thread_only()
    @checks.has_permissions(PermissionLevel.SUPPORTER)
    async def escalate(self, ctx, *, args: str = None):
        """Escalate a ticket to a staff department."""

        if not args:
            return await ctx.send(
                "Usage: `.escalate <department> <reason>`"
            )

        parts = args.split(maxsplit=2)

        # Support the two-word department name.
        if (
            len(parts) >= 2
            and parts[0].lower() == "team"
            and parts[1].lower() == "leaders"
        ):
            department = "team leaders"
            reason = parts[2] if len(parts) > 2 else ""
        else:
            department = parts[0].lower()
            reason = args[len(parts[0]):].strip()

        if department not in self.DEPARTMENTS:
            return await ctx.send(
                "Invalid department. Choose: `team leaders`, "
                "`management`, or `executives`."
            )

        if not reason:
            return await ctx.send(
                "Please provide a reason for the escalation."
            )

        settings = self.DEPARTMENTS[department]
        channel = ctx.thread.channel
        guild = ctx.guild

        role = guild.get_role(settings["role_id"])
        category = guild.get_channel(settings["category_id"])

        if role is None:
            return await ctx.send(
                f"The role for **{department.title()}** could not be found."
            )

        if not isinstance(category, discord.CategoryChannel):
            return await ctx.send(
                f"The category for **{department.title()}** could not be found."
            )

        # Move the ticket.
        try:
            await channel.edit(
                category=category,
                reason=f"Ticket escalated to {department} by {ctx.author}"
            )
        except discord.Forbidden:
            return await ctx.send(
                "I don't have permission to move this ticket."
            )
        except discord.HTTPException:
            return await ctx.send(
                "Something went wrong while moving this ticket."
            )

        # Save escalation details.
        await self.coll.update_one(
            {"channel_id": str(channel.id)},
            {
                "$set": {
                    "channel_id": str(channel.id),
                    "department": department,
                    "reason": reason,
                    "escalated_by": str(ctx.author.id),
                    "role_id": str(role.id),
                    "category_id": str(category.id),
                    "escalated": True,
                }
            },
            upsert=True,
        )

        # Send escalation notification.
        embed = discord.Embed(
            title="Ticket Escalated",
            description=(
                f"This ticket has been escalated to "
                f"**{department.title()}**."
            ),
            color=discord.Color.orange(),
        )

        embed.add_field(
            name="Reason",
            value=reason[:1024],
            inline=False,
        )

        embed.add_field(
            name="Escalated by",
            value=ctx.author.mention,
            inline=True,
        )

        embed.add_field(
            name="Department",
            value=department.title(),
            inline=True,
        )

        await channel.send(
            content=role.mention,
            embed=embed,
            allowed_mentions=discord.AllowedMentions(
                roles=True,
                users=False,
                everyone=False,
            ),
        )


async def setup(bot):
    await bot.add_cog(Escalate(bot))
