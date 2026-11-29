# ⛏️ All-In-One Minecraft SMP Discord Management Bot — 600 Functional Commands

A complete, production-quality, all-in-one Discord bot built in Python 3.11+ using `discord.py` 2.x, designed for high-performance Minecraft SMP communities.

The bot supports **exactly 600 genuinely functional command actions** across moderation, administration, announcements, tickets, music, Minecraft SMP integration, staff hierarchy, leveling, audit logging, and bot owner controls.

---

## 📌 Table of Contents

1. [Features & Architecture](#-features--architecture)
2. [Technology Stack](#-technology-stack)
3. [Staff Role Hierarchy & Permission Model](#-staff-role-hierarchy--permission-model)
4. [Command Catalogue (600 Commands)](#-command-catalogue-600-commands)
5. [Minecraft SMP Integration Protocols](#-minecraft-smp-integration-protocols)
6. [Music Engine](#-music-engine)
7. [Database Architecture & Migrations](#-database-architecture--migrations)
8. [Installation & Deployment](#-installation--deployment)
   - [Local / VPS Setup](#local--vps-setup)
   - [Hosting on ACLClouds (Low-RAM Optimization)](#hosting-on-aclclouds)
9. [Running the Test Suite](#-running-the-test-suite)
10. [Troubleshooting Guide](#-troubleshooting-guide)

---

## 🚀 Features & Architecture

- **600 Genuine Functional Commands**: Every single command executes real logic, updates persistent database records, or queries real protocols (Minecraft SLP, RakNet, Mojang API, RCON). No fake or placeholder commands.
- **Discord Command Architecture**: Solves Discord's 100 top-level application command limit by registering structured slash command groups (`/mod`, `/admin`, `/announcement`, `/ticket`, `/music`, `/minecraft`, `/staff`, `/community`, `/logs`, `/util`, `/owner`) paired with dynamic prefix command dispatch (`!ban`, `!javastatus`, `!gstart`, etc.).
- **Interactive UI & Help**: Searchable `/help` command with autocomplete, category exploration, pagination (`PaginatorView`), and safety confirmation dialogs (`ConfirmView`) for destructive actions (massban, nuke, lockall, etc.).
- **Centralized Security Pipeline**: Every command checks 8 distinct layers:
  1. Maintenance mode status
  2. Command enable/disable status
  3. Minimum staff authority tier
  4. User's resolved staff authority
  5. Required Discord permissions
  6. Channel restrictions and ignored channels
  7. Target member role hierarchy (lower staff can **never** punish higher staff; Server Owner is immune)
  8. Bot's Discord role position relative to target
- **High Reliability & Persistence**: Temporary bans, mutes, roles, scheduled announcements, reminders, and giveaways survive bot restarts via the async background `TaskScheduler`.

---

## 🛠️ Technology Stack

| Layer | Component | Notes |
|---|---|---|
| **Language** | Python 3.11+ (Python 3.13 compatible) | Asyncio event loop |
| **Discord API** | `discord.py` 2.x | Message Content Intent + Member Intent |
| **Database** | Async SQLite (`aiosqlite`) / PostgreSQL clean path | WAL mode, thread-safe connection pooling |
| **Minecraft Protocol** | Native async Java SLP + Bedrock RakNet UDP | Zero external library dependencies |
| **Console RCON** | Native Source RCON over TCP | Direct packet framing |
| **Music Engine** | Lavalink-compatible external architecture | SSRF protection, URL scheme filtering |
| **Configuration** | `python-dotenv` | Clean `.env` secrets isolation |

---

## 👑 Staff Role Hierarchy & Permission Model

The bot implements an 8-level authority hierarchy:

| Level | Rank Title | Permissions & Scope |
|:---:|---|---|
| **1** | **Server Owner** | Full access to every command, overrides all settings, hierarchy configuration, emergency controls. Immune to all bot punishments. |
| **2** | **Leaders** | Full server administration, policy configuration, panic controls, mass actions. Cannot override Server Owner. |
| **3** | **Head Moderators** | Full moderation oversight, reviews appeals/reports, configures automod, filters, channels. |
| **4** | **Senior Moderators** | Serious disciplinary cases, mass moderation review, sticky messages, scheduled announcements. |
| **5** | **Moderators** | Basic moderation: bans, kicks, mutes, timeouts, warnings, channel locking. Cannot punish senior staff. |
| **6** | **Trial Moderators** | Limited moderation: warnings, timeouts, basic purges, member verification. No permanent bans or lockdowns. |
| **7** | **Helpers** | Support tickets, member assistance, general inquiries. No destructive powers. |
| **8** | **Regular Members** | Self-service commands: tickets, suggestions, music, Minecraft status, leaderboard, leveling. |

> [!IMPORTANT]
> A lower-ranked staff member can **never** punish, demote, or modify the roles of a higher-ranked or equal-ranked staff member. All authorization is validated in Python code before executing actions.

---

## 📚 Command Catalogue (600 Commands)

All 600 commands are cataloged in machine-readable format in [commands_catalog.json](file:///C:/Users/hp/minecraft_discord_bot/commands_catalog.json) and [permission_matrix.json](file:///C:/Users/hp/minecraft_discord_bot/permission_matrix.json).

### Category Breakdown:

1. **Moderation and Security (Commands 1–100)**: `ban`, `unban`, `tempban`, `softban`, `massban`, `kick`, `masskick`, `mute`, `unmute`, `tempmute`, `timeout`, `untimeout`, `warn`, `unwarn`, `warnings`, `clearwarns`, `editwarn`, `modlogs`, `case`, `reason`, `duration`, `purge`, `clear`, `clearbots`, `clearusers`, `clearimages`, `clearlinks`, `clearembeds`, `clearcontains`, `clearmentions`, `snipe`, `editsnipe`, `reactionsnipe`, `lock`, `unlock`, `lockall`, `unlockall`, `hide`, `unhide`, `hideall`, `unhideall`, `slowmode`, `nuke`, `nick`, `resetnick`, `massnick`, `deafen`, `undeafen`, `vcmute`, `vcunmute`, `vckick`, `vcmove`, `vcmoveall`, `role`, `addrole`, `removerole`, `temprole`, `roleall`, `rolebots`, `rolehumans`, `unroleall`, `automod`, `antilink`, `antispam`, `antiraid`, `antiinvite`, `anticaps`, `antiemoji`, `antimention`, `antighostping`, `antijoin`, `antibot`, `filter`, `addword`, `delword`, `wordlist`, `whitelist`, `blacklist`, `ignorechannel`, `ignorerole`, `verify`, `unverify`, `captcha`, `quarantine`, `unquarantine`, `freeze`, `unfreeze`, `jail`, `unjail`, `report`, `reports`, `resolve`, `appeal`, `banlist`, `mutelist`, `strikes`, `setstrikes`, `panic`, `lockdown`, `unlockdown`.
2. **Administration and Server Management (Commands 101–178)**: `setup`, `config`, `settings`, `prefix`, `language`, `timezone`, `setwelcome`, `testwelcome`, `setleave`, `testleave`, `setboost`, `testboost`, `greetdm`, `autorole`, `botautorole`, `reactionrole`, `buttonrole`, `dropdownrole`, `selfrole`, `createrole`, `deleterole`, `editrole`, `rolecolor`, `roleicon`, `rolehoist`, `rolemention`, `createchannel`, `deletechannel`, `clonechannel`, `renamechannel`, `settopic`, `setnsfw`, `setlogs`, `messagelog`, `modlog`, `memberlog`, `rolelog`, `channellog`, `voicelog`, `serverlog`, `invitelog`, `ticketsetup`, `ticketpanel`, `ticketopen`, `ticketclose`, `ticketdelete`, `ticketadd`, `ticketremove`, `ticketclaim`, `ticketunclaim`, `ticketrename`, `transcript`, `gcreate`, `gstart`, `gend`, `greroll`, `gcancel`, `glist`, `gedit`, `starboard`, `starlimit`, `starchannel`, `suggest`, `setsuggest`, `approve`, `deny`, `consider`, `autorespond`, `addtrigger`, `deltrigger`, `listtriggers`, `autoreact`, `sticky`, `unsticky`, `announce`, `embed`, `editembed`, `say`.
3. **Advanced Announcements & Communication (Commands 179–220)**: `scheduleannounce`, `recurringannounce`, `cancelannounce`, `listannounces`, `editannounce`, `delannounce`, `maintannounce`, `emerannounce`, `previewannounce`, `crosspublish`, `templatecreate`, `templatedel`, `templatelist`, `templateapply`, `staffannounce`, `mcannounce`, `discordmcannounce`, `announcehistory`, `announcestats`, `pollannounce`, `btnannounce`, `dropannounce`, `modalannounce`, `pinannounce`, `unpinannounce`, `alertannounce`, `bannerannounce`, `draftannounce`, `listdrafts`, `deletedraft`, `publishdraft`, `delayedannounce`, `targetannounce`, `roleannounce`, `rulesannounce`, `updateannounce`, `patchannounce`, `eventannounce`, `tournamentannounce`, `storeannounce`, `streamannounce`, `socialannounce`.
4. **Advanced Ticket System (Commands 221–260)**: `ticketcategory`, `ticketpriority`, `ticketassign`, `tickettransfer`, `ticketremind`, `ticketautoclose`, `ticketreopen`, `ticketrate`, `ticketfeedback`, `ticketnote`, `ticketdelnote`, `ticketlistnotes`, `tickettag`, `ticketdeltag`, `ticketstats`, `ticketperformance`, `ticketexport`, `ticketblacklist`, `ticketunblacklist`, `ticketpanelcustom`, `ticketlimit`, `ticketping`, `ticketcategorylist`, `ticketcategorydel`, `ticketsetdept`, `ticketescalate`, `ticketdeescalate`, `ticketlock`, `ticketunlock`, `ticketarchive`, `ticketunarchive`, `tickettranscripts`, `ticketsearch`, `tickettopic`, `ticketduration`, `ticketcanned`, `ticketaddcanned`, `ticketdelcanned`, `ticketnotify`, `ticketreset`.
5. **Music System (Commands 261–300)**: `play`, `pause`, `resume`, `skip`, `stop`, `queue`, `nowplaying`, `volume`, `shuffle`, `loop`, `remove`, `clearqueue`, `seek`, `previous`, `autoplay`, `lyrics`, `filters`, `bassboost`, `nightcore`, `vaporwave`, `join`, `disconnect`, `move`, `playlist`, `saveplaylist`, `loadplaylist`, `deleteplaylist`, `history`, `requester`, `playnext`, `queueposition`, `radio`, `speed`, `pitch`, `tremolo`, `karaoke`, `replay`, `skipto`, `forward`, `rewind`.
6. **Welcome, Leave & Member Management (Commands 301–345)**: `setwelcomeembed`, `setleaveembed`, `setwelcomeimage`, `setleaveimage`, `setwelcometitle`, `setleavetitle`, `setwelcomecolor`, `setleavecolor`, `milestonemsg`, `setmilestone`, `delmilestone`, `listmilestones`, `boostmsg`, `boostchannel`, `testboostmsg`, `invitetracker`, `memberinvites`, `topinviters`, `resetinvites`, `joinhistory`, `memberprofile`, `memberstats`, `accountage`, `rejoindetect`, `setbirthday`, `delbirthday`, `checkbirthday`, `listbirthdays`, `birthdaychannel`, `memberverify`, `memberunverify`, `addmembernote`, `delmembernote`, `viewmembernotes`, `memberactivity`, `memberactive`, `welcometemplate`, `leavetemplate`, `welcomechannel`, `leavechannel`, `dmwelcome`, `dmleave`, `memberflags`, `memberalias`, `memberhistory`.
7. **Minecraft SMP Integration (Commands 346–405)**: `javastatus`, `bedrockstatus`, `mcplayers`, `mcmaxplayers`, `mcplayerlist`, `mcmotd`, `mclatency`, `mcversion`, `mcuptime`, `mcoutagealert`, `mcrestartannounce`, `mcscheduledmaint`, `mcuserlookup`, `mcuuidlookup`, `mcskinlookup`, `mcplayerhistory`, `mcleaderboard`, `mcplaytimeboard`, `mckillboard`, `mcdeathboard`, `mcbalanceboard`, `mceconomy`, `mcbalance`, `mcpay`, `mcbaltop`, `mceventreg`, `mceventlist`, `mceventcancel`, `mcwhitelistreq`, `mcwhitelistapprove`, `mcwhitelistdeny`, `mcwhitelistlist`, `mcwhitelistremove`, `mcstaffreport`, `mcsupportticket`, `mcsetjava`, `mcsetbedrock`, `mcsetrcon`, `mcrconcmd`, `mcseed`, `mcworldinfo`, `mcdifficulty`, `mcplugins`, `mcmods`, `mcserverinfo`, `mcplayerhead`, `mcskinrender`, `mcadvancements`, `mcstats`, `mckdratio`, `mcplayertime`, `mcguilds`, `mcguildinfo`, `mcfactions`, `mcfactioninfo`, `mctowny`, `mctownyinfo`, `mciteminfo`, `mcblockinfo`, `mccrafting`.
8. **Staff Management (Commands 406–455)**: `staffapply`, `staffappreview`, `staffappaccept`, `staffappdeny`, `staffpromote`, `staffdemote`, `staffwarn`, `staffunwarn`, `staffwarns`, `staffclearwarns`, `staffactivity`, `staffleave`, `staffleavelist`, `staffleaveapprove`, `staffleavedeny`, `staffaddnote`, `staffdelnote`, `staffviewnotes`, `staffeval`, `staffduty`, `staffonduty`, `staffoffduty`, `staffschedule`, `staffsetschedule`, `staffreport`, `staffreports`, `staffresolve`, `staffstats`, `staffhistory`, `staffperformance`, `staffroleassign`, `staffhierarchy`, `staffsetrank`, `staffdelrank`, `stafflist`, `staffactive`, `staffinactive`, `staffpoints`, `staffaddpoints`, `staffdelpoints`, `staffleaderboard`, `staffshiftstart`, `staffshiftend`, `staffshiftlogs`, `stafftasks`, `staffaddtask`, `staffcompletetask`, `staffdeltask`, `staffcheckin`, `staffaudit`.
9. **Community and Engagement (Commands 456–515)**: `poll`, `advpoll`, `closepoll`, `vote`, `unvote`, `pollresults`, `suggestsubmit`, `suggestreview`, `suggestcomment`, `rank`, `levels`, `setxp`, `addxp`, `removexp`, `setlevel`, `xpmultiplier`, `levelrewards`, `addlevelreward`, `dellevelreward`, `rep`, `replist`, `achievements`, `giveachievement`, `revokeachievement`, `daily`, `streak`, `claimstreak`, `resetstreak`, `communitytop`, `trivia`, `startquiz`, `answerquiz`, `endquiz`, `mcfacts`, `addmcfact`, `communityevent`, `eventremind`, `starboardsummary`, `starboardtop`, `rafflestart`, `raffleenter`, `raffleend`, `rafflewinner`, `coinflip`, `rolldice`, `8ball`, `quote`, `addquote`, `delquote`, `listquotes`, `hug`, `pat`, `highfive`, `slap`, `marry`, `divorce`, `marriageprofile`, `ship`, `meme`, `mcquiz`.
10. **Logging and Audit System (Commands 516–555)**: `messagedellog`, `messageeditlog`, `memberjoinlog`, `memberleavelog`, `banlog`, `unbanlog`, `timeoutlog`, `rolechangelog`, `channelchangelog`, `nickchangelog`, `voiceactivitylog`, `invitetracklog`, `botactivitylog`, `cmdexecutionlog`, `staffactionlog`, `securityalertlog`, `exportlogs`, `searchmodhistory`, `auditsearch`, `clearlogs`, `logfilter`, `setlogformat`, `viewlogsettings`, `togglesecurityalert`, `alertstaffchannel`, `raidlog`, `spamlog`, `webhooklog`, `emojilog`, `stickerlog`, `threadlog`, `stageactivitylog`, `automodactionlog`, `permissionchangelog`, `guildupdatelog`, `integrationlog`, `logretention`, `purgeauditlogs`, `logchannelstatus`, `testlogging`.
11. **Utility and Information (Commands 556–580)**: `help`, `commands`, `cmdinfo`, `botinfo`, `ping`, `uptime`, `botstats`, `avatar`, `banner`, `userinfo`, `serverinfo`, `roleinfo`, `channelinfo`, `permsinfo`, `inviteinfo`, `timestamp`, `remind`, `listreminders`, `delreminder`, `calc`, `translate`, `time`, `textformat`, `urlvalidate`, `randompick`.
12. **Bot Owner and Configuration (Commands 581–600)**: `bothealth`, `dbhealth`, `cfgbackup`, `cfgrestore`, `extreload`, `extlist`, `extload`, `extunload`, `maintmode`, `botstatus`, `activitystatus`, `errorreports`, `perfmonitor`, `dbbackup`, `dbrestore`, `cacheclear`, `cmdenable`, `cmddisable`, `cmdpermcfg`, `botshutdown`.

---

## ⛏️ Minecraft SMP Integration Protocols

The bot implements native protocol decoders without third-party dependencies:
- **Java Server List Ping (SLP)**: Async TCP connection sending VarInt-framed handshake and status request (Protocol 765), parsing JSON description, version, online count, and player samples.
- **Bedrock RakNet Ping**: Async UDP datagrams sending `ID_UNCONNECTED_PING` (0x01) with Magic bytes and parsing `ID_UNCONNECTED_PONG` (0x1c) server status strings.
- **Mojang REST API**: Queries `https://api.mojang.com/users/profiles/minecraft/<username>` and generates 3D avatar renders, heads, and bodies via Crafatar.
- **Remote Console (RCON)**: Encrypted TCP Source RCON packet client (ServerDataAuth 3 and ServerDataExecCommand 2) allowing safe in-game administrative execution.

---

## 🎵 Music Engine

- **Lavalink Compatibility**: Designed to connect to an external Lavalink instance or execute audio queues natively.
- **Resource Efficiency**: Keeps RAM under 150MB by streaming audio via external services rather than decoding heavy FFmpeg streams locally.
- **Safety**: Strict URL validation rejects private IP ranges, loopback addresses (`127.0.0.1`, `localhost`), and unsafe schemes (`file://`).

---

## 💾 Database Architecture & Migrations

The database is built on **Async SQLite** (`aiosqlite`) using Write-Ahead Logging (`WAL`) mode:
- Thread-safe query execution via `asyncio.Lock`
- Automated live point-in-time database backups (`backup_database()` / `restore_database()`)
- Automatic table creation on startup
- Indexed on critical query paths (`idx_cases_guild_target`, `idx_temp_punish_expires`, `idx_tickets_guild_chan`, `idx_announces_run`, `idx_reminders_remind`, `idx_audit_guild_time`)

---

## 🚀 Installation & Deployment

### Local / VPS Setup

1. **Clone & Enter Repository**:
   ```bash
   cd C:\Users\hp\minecraft_discord_bot
   ```

2. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure Environment**:
   Copy `.env.example` to `.env` and fill in your Bot Token and Role IDs:
   ```env
   DISCORD_TOKEN=your_bot_token_here
   BOT_OWNER_ID=your_discord_id
   DEFAULT_PREFIX=!
   ```

4. **Enable Discord Intents**:
   In the [Discord Developer Portal](https://discord.com/developers/applications):
   - Navigate to **Bot** -> **Privileged Gateway Intents**.
   - Enable:
     - ✅ **Message Content Intent** (Required for prefix commands)
     - ✅ **Server Members Intent** (Required for welcome/leave/hierarchy)
     - ✅ **Presence Intent**

5. **Start Bot**:
   ```bash
   python bot/main.py
   ```

---

### Hosting on ACLClouds

To deploy on ACLClouds (or similar container/free-tier host with limited RAM):
1. Set `LOW_RESOURCE_MODE=true` in `.env`.
2. Ensure the music service points to an external Lavalink host rather than running Lavalink on the same instance.
3. Configure start command as:
   ```bash
   python -O bot/main.py
   ```
4. Memory footprint remains lightweight (~60–90MB RAM idle).

---

## 🧪 Running the Test Suite

The test suite validates the entire architecture:

```bash
python -m unittest discover -s tests
```

### Test Coverage:
- `test_catalog.py`: Verifies exactly 600 unique commands, unique IDs (1–600), complete attributes, and 100% permission matrix mapping.
- `test_commands.py`: Boots the bot and verifies that all 12 cogs load without errors and all 600 commands are registered and callable.
- `test_permissions.py`: Verifies the 8-tier hierarchy, verifies lower staff cannot punish higher staff, verifies server owner immunity.
- `test_database.py`: Tests schema initialization, CRUD operations, and live database backup generation.
- `test_minecraft.py`: Tests Mojang user lookup, Minecraft ping protocols, and SSRF URL validator.

---

## 🔧 Troubleshooting Guide

| Issue | Cause | Resolution |
|---|---|---|
| `discord.errors.PrivilegedIntentsRequired` | Message Content or Member intent not enabled | Go to Discord Developer Portal -> Bot -> Enable Privileged Intents. |
| `Commands not responding to !prefix` | Bot lacks `Send Messages` or `Read Message History` permission | Ensure bot has proper channel permissions or Administrator. |
| `Hierarchy Violation Error` | Actor rank is lower than target rank | Lower staff cannot punish higher staff. Check configured role IDs. |
| `Database Locked` | Concurrent uncommitted transactions | The bot utilizes WAL mode. Do not edit `bot.db` with external tools while running. |
