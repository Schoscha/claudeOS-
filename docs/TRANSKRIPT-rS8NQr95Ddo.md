# Vollständiges Transkript: The NEW Claude OS Is Disgustingly Good (Here's How To Build It)

- **Kanal:** Chase AI
- **URL:** https://www.youtube.com/watch?v=rS8NQr95Ddo
- **Dauer:** 18:31
- **Extrahiert am:** 2026-12-04

## Kapitel
- `0:00` The Demo
- `1:46` How It Works
- `4:00` Layer 1: The Skill Backbone
- `7:43` Layer 2: The Second Brain
- `12:28` Layer 3: The Interface
- `17:02` Package It for a Team or Clients
- `18:09` Get My Exact Setup

## Transkript (149 Segmente)

[0:00] Hey Chase, I'm here. What do you need?
[0:02] Hey, so what's going on in this morning's brief from yesterday morning's brief? Amazon dropped Erggo. It's their first serious
[0:10] US opens model aimed actually. Can you just pull up the brief for me so I can read it? Sure. Just pulling it up now.
[0:18] And while I'm reading it, can you tell me what's going on tomorrow?
[0:23] Tomorrow you've got morning intel review at 8, editing the Cloud OS rough cut at 9, thumbnail.
[0:30] Actually, you know what I would like you to do? Can you actually create a one-pager kind of explaining everything that's going on with Erggo right now?
[0:40] Sure. Just give me a sec. I'll start that.
[0:43] So, what you just heard right there was my Claude Agentic OS in action. And today, I'm going to break down how you can create something like this for yourself. Now, this is a three layer
[0:51] system. The backbone of this entire thing is my custom skill library. Next to that, we have our Obsidian second brain. And this is all tied together
[1:00] with the interface you just saw, which includes the number one voice model in the world. And we'll talk about that more in a little bit. Now, you can run this both as a web app or as a plug-in
[1:08] inside of Obsidian. Both of them have access to a terminal. So, I have access to the Cloud CLI right here. The dashboard you see here can be filled with whatever custom metrics you want.
[1:18] For me, it has a bunch of stuff related to my social media stats, my usage, what's going on in my calendar. The back end by default runs on cloud code, but
[1:25] with one click, I can have it running with codecs. And like I just mentioned, it is fully customizable. So, whatever you want, this thing can be. And it
[1:34] allows you to have a little bit more flexibility than what you would normally get inside of the terminal or even the desktop app. And the cool thing is we can package this. We can hand it to
[1:42] teammates or we can even sell this to clients if you're in the agency business. Now, before we go into how every individual layer works, let's look
[1:50] at the architecture from a thousand foot view. So, here's how the cloud OS works.
[1:54] So, you talk to it just like you heard inside of the demo, and it's going to go down one of two paths. Either you're inside the Obsidian plugin or you're in
[2:01] sort of this web app, Jarvis Hood. From there, your request goes to the bridge.
[2:05] This is pretty much the brain. And the brain is going to speak to you through two different manners. what you heard the first time was the best AI voice system in the game right now and that is
[2:14] the brand new open AI live or this runs in a completely local fashion. So we actually have the ability to do local
[2:22] voice mode as well where we use whisper to kind of transcribe what you say and then we use Kakoro for voice. Think of like your own 11 Labs that actually runs
[2:30] on your machine. From there your request gets sent to Jeb. Jeb acts as a model router and decides how important or how
[2:38] much power your request needs. If it's tier one, we're pretty much going off save data. We can give you a very quick response. Remember in the beginning where I said, "Hey, what's going on with
[2:46] my morning brief?" Well, the morning brief, which actually runs on an automation, was already loaded into the server, so I could get a very quick response. They didn't need to generate that on the fly. If it's something that
[2:55] we just need a quick answer, but requires some sort of AI, we're going to send that to a small model like Haiku or Luna. And if Jev thinks this requires, you know, some of the big boys, this will be sent to either Opus or Soul.
[3:06] Everything you say gets recorded and all deliverables also gets saved inside of our obsidium vault which acts as our second brain. This is the general
[3:14] architecture of our cloud OS. But before we move into layer number one, which is the skill architecture, a quick word from today's sponsor, me. So if you want
[3:22] to learn how to master cloud code, no matter your technical background, then you need to get your hands on my Claude code masterass. I just released a new
[3:29] version of this and now has 48 modules and we go from the fundamentals all the way to more advanced topics like how to create your own video editor inside of
[3:38] Claude, how to create your own agentic OS and I give you all of my private skills, workflows, everything I use
[3:45] day-to-day. We focus on real practical use cases so by the time you've completed the master class, you can put your skills to use on whatever your
[3:53] personal project is. So, if this is something you're interested in, you can find it inside of Chase AI Plus. I will put a link to it in the pin comment. So,
[4:00] let's talk about how to build the first and most important layer of your Cloud Agentic OS, and that is the skill backbone. Most of the power of your
[4:09] Cloud OS is going to be based on how much time you spend on cultivating these skills. That's because everything you see on this dashboard and most of the
[4:17] responses you're going to get from the OS are going to be based on some sort of deliverable a skill is bringing you. All these system vitals are from skills.
[4:24] These directors are from skills. How it grabs stuff from my calendar is based on skills. The morning brief is from skills. The GitHub trending from skills.
[4:30] On and on and on and on. You see this in even more detail on the Obsidian side.
[4:34] All the stuff on the audience tab and the research tab. This is all coming from skills. So, how to create skills that actually drive value. Well, the
[4:41] truth is there's not one set of skills that's necessarily going to drive value for everybody. This is very, very custom and it depends on what you actually do
[4:50] in your daytoday life. But luckily, creating a large, vast set of skills that make sense for you is actually
[4:58] pretty easy. Alls you need to do is talk to Claude. So, for me, I have a ton of skills that are all related to different
[5:06] parts of my business. I have stuff related to research. I have stuff related to content. I have stuff related to clients, stuff related to sales, on and on and on and on. You probably have
[5:14] a bunch of different domains in your life, whether that's strictly a personal thing or in your business. And the idea is we need to figure out what tasks you
[5:22] complete every single day and what tasks you complete every single week and try to turn those into skills and potentially into automations so that our
[5:31] agentic OS can call on those skills at will. It's either going to call on those skills when we actually tell it to explicitly over voice or we're just going to turn it into a set buttons. I
[5:39] can click on the web app or just click it here on the Obsidian plugin. And turning these skills into clickable little buttons might sound kind of dumb, but it's actually very important if
[5:48] you're someone who's going to give this to teammates who aren't really technical. You know, at this point, I could pretty much have anybody sit in front of my computer. They're sitting in front of my Claude OS and they're just
[5:55] clicking buttons that are related to skills, and it's going to work the same way for them as it does for me. And that idea also extends to potential clients.
[6:01] So, alls we're going to do is open up Claude Code, turn on our microphone, and just give it a stream of consciousness.
[6:08] You should probably talk to it for no less than 10 minutes. The more the better. This doesn't have to be coherent. And you're just going to explain everything you do in a normal
[6:16] day down to like the minute. Explain your average task. What do you do in the morning? Are you looking at emails?
[6:23] Which emails are you working on? Are you supposed to look at reports afterwards?
[6:26] What do you do in the afternoon? How do you close out your day? On and on and on and on. The idea is I am just going to download all the context of my brain and
[6:34] my life into Claude. And at the end, I'm going to give it a prompt like this. All right, Claude, I just gave you everything I do over the course of the
[6:42] week based on this conversation and also based on the logs of how I've used you over the last 30, 60, 90 days, can we
[6:50] create some skills that can basically do these tasks for us? And from there, Claw is going to do exactly that. And you will probably be surprised at the
[6:58] breadth and depth of the skills it's going to generate for you. Now, once those skills are created, now you have to do a little work on your end. And you need to verify that these skills
[7:06] actually work. I suggest manually using these skills inside of Claude for at least a week or so, like manually calling on them because you're probably
[7:14] going to want to make some micro adjustments depending on how detailed you were in telling Claude how you wanted it to complete certain things.
[7:20] But by the end of the week, you should have a pretty good grasp on which skills you want to keep and also you should have a very good idea of which skills we can just turn into automations. Again,
[7:29] we can just prompt Claude code to do that. We can do it manually inside the desktop app. you know, just go to schedule task and do that. Or you can just prompt it and say, "Hey, can we
[7:37] take skill A, B, and C and have them run every day at 8 a.m.?" Once you've done that, you've now laid the foundation for your Cloud OS. Now, step two is creating
[7:45] our second brain using an Obsidian Vault. Now, let me get this out of the way very quickly by simply creating a second brain with Obsidian Vault. This
[7:54] doesn't necessarily enhance Claude's memory by like any considerable degree.
[7:59] If anyone's telling like, "Oh, if you just create a second brain for Claude, it's going to make it remember all these things." That's not really true.
[8:05] Claude's actually very good at remembering things. Even if we have pretty piss poor organization, the second brain is really to keep you
[8:12] organized. And when we scale this out to thousands and thousands of documents if we have some sort of folder structure that makes sense, it will speed ups
[8:20] claude process because we're essentially handing it a map and it knows exactly where to go to find things versus it just being, you know, essentially just a mess of files on a floor and we're
[8:29] telling Claude, hey, pick up the files, you know, where to find it. The other cool thing is Obsidian is free, which is nice and turning it our whole Agentic OS into a plug-in inside of Obsidian is
[8:37] also really easy for Claude to do. So, kind of a two for one there. So, you're going to download Obsidian. And when you spin up Obsidian, it's going to ask you
[8:45] what you want your vault to be. We can either create a vault or designate it designate a folder as the vault. And when we talk about the vault, all we're saying is where do you want your Claw
[8:54] OS, where do you want your vault to live? This is just a folder on your computer. It can be any folder you want.
[8:58] I suggest making a new one. You can call it whatever you want. I just call mine the vault. From there, we want to organize our second brain, which just
[9:06] means setting up some sort of folder structure that makes sense. A very common one that you will hear is the Carpathy rag system. And I say rag in
[9:14] air quotes because this is not a true rag system. This is just one technique for organizing a second brain for Claude. This is all based on this Andre
[9:23] Carpathy tweet that went viral a while back. And here's the gist of it. We have our main folder. That's the vault.
[9:28] Underneath there, we have three subfolders. We have a raw, we have a wiki, and then we have our outputs. Raw is exactly what it sounds like. This is
[9:36] just like a dumping grounds for random files and stuff that we want Claude to remember. The wiki section kind of like a Wikipedia page. It's taking a look at
[9:43] all this raw information. Let's say we had Claude do a bunch of research on, you know, AI voice systems. Well, I have
[9:51] a bunch of junk in there. Not really junk, but just sort of random data. How about I turn all that random data into a Wikipedia style article that breaks down
[9:58] everything I need to know about AI voice systems? Well, that would go in the wiki section. Furthermore, what if I wanted to create a website or a slide deck
[10:05] about that very same topic? Well, that would go into the outputs section. So, sort of a very clear delineation of where things go. Now, in between this
[10:13] top level folder and these subfolders would be an index.md.
[10:18] This is just a text file and this would be at every single level of our second brain that explains, hey, here's all the subfolders that are in this folder and
[10:27] here's what's inside them. This is really important because it acts as a map for Claude when it is navigating our second brain folder structure. Remember I said this isn't a thousand% necessary.
[10:37] Having the setup isn't going to make it infinitely better in terms of memory, but as we ramp up the amount of files in here, yes, this can help. It's telling Claude where stuff is. And this also
[10:46] helps you if you as a human ever need to get in here and look at stuff manually.
[10:49] Beyond that, there are some advantages to the Obsidian system of being able to link different markdown files. So if you ever kind of want Claude to pull a thread on a particular topic, it's going
[10:58] to be able to find everything relevant for you. And so you take all that together and this becomes the second brain of your Claude OS. Everything you
[11:06] want it to remember goes here. And this becomes the folder that your Claude OS runs in. All your deliverables are going to sit here. Everything you talk about is going to be recorded here. This is
[11:15] essentially ground zero. This vault folder is also where you are going to want to put your agents.md. And I say agents.mmd instead of a claw.md because
[11:22] you may want to be switching between codecs and clawed code. Or hell, you could even have anti-gravity be the backbone of your agentic OS. Inside of
[11:30] that agents MD, I wouldn't go too crazy with it. I'm definitely of the opinion that when it comes to agents.mmd and claw.mds, less is more. But since this
[11:38] is sort of acting as both an orchestrator and as a personal assistant, I would put information about like, hey, this is what I'm about.
[11:45] Here's kind of what I want you to do in terms of day-to-day tasks. And by the way, here's sort of what the folder structure looks like inside of the vault. And the last thing I'll say on
[11:53] folder structure is you don't have to necessarily do the Carpathy method. Mine is a little bit different. It just needs
[12:00] to be organized in a way that makes sense for you. And also, if you're like, "Hey, Chase, like I have a million folders all over my computer." And you're saying, "Create this new vault thing. How do I get all that folders and
[12:09] information in there?" Just tell Claude to do it for you. Just give it a prompt like, "Hey, Claude, I'm setting up an Obsidian Second Brain. I want it to be
[12:17] organized in a way that makes sense based on how I work. By the way, here's all the folders that have information.
[12:22] Can you organize for this? Can you organize this for me within my second brain? And it'll do it for you. So, don't stress too much about that. So, we have the skills. We have the second brain. Now comes the user interface.
[12:33] This is where we create this dashboard.
[12:35] This is where we start bringing in things like the voice system. So, like I said, you have two options for this thing. either you go the web app
[12:42] direction that we're looking at here or you go the Obsidian plug-in direction.
[12:46] Both of them work just fine. It's really personal preference. Some things I suggest you have on here. First of all,
[12:53] some sort of dashboard metrics. What is it you need to have eyes on at all times? For me, that's stuff to do with my social media. For you, probably has
[13:01] stuff to do with your calendar. You can also throw stuff like your daily usage in here. I would also have a section that includes some sort of skill
[13:10] library. So, I have skills that I use all the time that are just a button click away or I can click browse all my skills. If I click something like GitHub
[13:18] trending, it's now going to be running the GitHub trending in the background.
[13:22] And when I say it runs in the background, like we talked about in the architecture where it can shoot off into different models, all those models are running headlessly. So, it's just like
[13:30] cloud code or CEX is running in the background inside the terminal. It's just happening invisibly. So, it ran that GitHub training skill in the background and then when I click on it,
[13:38] it'll pull it up for me. So here it is like all these links work. I click on them, it pulls up that particular GitHub repo, etc. Now let's talk a little about
[13:46] the voice mode because this is how you primarily interact with it. What you heard at the beginning was me using the brand new OpenAI live voice chat and
[13:54] this thing is awesome. Like you heard very easy to talk with it. Like we'll start a call right now and you can just like hear the back and forth. It's just like so smooth.
[14:03] Hi Chase. Ready when you are. What's up?
[14:06] Yeah. What was the biggest news in AI uh today? Again, I forgot.
[14:10] Amazon Ergo, an open weights model that they say ranks first among US open weights models on coding benchmarks.
[14:18] That's Wait, when did uh So that's you're saying that's from Amazon. Yeah. Yep. Amazon published.
[14:25] Yeah. So very very smooth. Now the thing is though when we use the open AI live voice mode, this does cost money. It is
[14:33] 5 cents per minute while you're actively talking to it, but it also has a standby mode. So, if you tell it to do something and then like 20 seconds, 30 seconds
[14:42] pass, you can adjust that. It goes into a standby mode and that is only 2 cents a minute. And right away, you're probably like, "Oof, I don't really know if I want to pay all that." Well, if
[14:50] you're someone who's on a chat GPT subscription, you're actually in luck.
[14:53] Like, for example, if you are on the $100 a month chat GBT subscription, you're thrown API credits. Like, they just give you API credits every single
[15:01] month. And you can attach those API credits to your OpenAI API account. So if you have any sort of chat GBT
[15:09] subscription, integrating the OpenAI Live is essentially free. Like you can use this hours every day without ever hitting that limit, especially if you're
[15:15] on a $200 a month. So that's something very few people talk about. The OpenAI Live just came out, I think last week, the latest version of it. And it is by
[15:24] far, I think, the best voice AI on the planet because it itself has its own AI system. So, it's able to act as an
[15:32] orchestrator. Like, I tell it to do stuff. It's essentially controlling that entire cloud OS stack. It's sending stuff to Jeb. It's having different AIs
[15:40] in the background do stuff, and then it's talking to me. But again, it's running on a clawed code back end, but I get the OpenAI voice, which is pretty
[15:48] sick. This is that same exact thing inside of the Obsidian plugin. And the cool thing is once you get it up and running, you can be tabbed out doing stuff as well. Just very similar. I
[15:56] pretty much created this. I based it off of how the voice mode works inside of Codeex, which I think is definitely one of their better products. I think the other big thing is having access to the
[16:05] terminal here because sometimes you kind of just want to get into the weeds with things and just kind of type it out and talk to it in the command line. And so
[16:12] having that integrated as well also super easy to do, especially inside of Obsidian, like there's an actual Obsidian plugin that is purely for terminal use. And so here on the screen
[16:20] is a prompt that can get you started with creating this web app layer over the skill backbone. and Obsidian Second
[16:28] Brain you've already created. Now, you're going to have to massage it a little bit because you're going to want some custom things on there, but this is going to get you a step in the right
[16:36] direction. In terms of visuals, give it as many references as possible in terms of images or dashboard aesthetics you want to kind of mimic. And once you have
[16:45] the web app version where you like it, turning that into an equivalent Obsidian plug-in isn't too hard. Just give it a prompt like this one, pretty much
[16:52] saying, "Hey, here's the Agentic OS we have in the web app. I want you to create an Obsidian plug-in equivalent
[16:59] that runs in the Obsidian app. Now, lastly, talk about kind of packaging this, sharing this with teammates as well as giving it to clients because
[17:07] this is something you can do. Tons of people in my community have created Agentic OS systems for clients. Now, the biggest struggle I'll tell you right now
[17:15] is the actual install. Your best bet is once you've created this for yourself is essentially uploading it to a private GitHub and then talking through it with
[17:24] cloud code of how to add essentially an onboarding package to someone who's cloning that same GitHub repo. And so
[17:32] that onboarding package is going to have to assume they've pretty much never used cloud code before and it'll pretty much walk them through all the steps we just talked about. So you take your entire
[17:40] agenda OS system, put it into GitHub, and then when someone clones it when they open it with cloud code, it should ask them like, "Hey, what skills do you want? Oh, you haven't done any skills
[17:48] yet? Well, let's talk through everything you do in day-to-day and create their skills. Oh, where's your obsidian vault?
[17:53] You haven't done it yet. All right, download it. All right. Okay, now let's organize it for you." So on and so forth. And that is how you would set it
[18:00] up for clients and for members of your team. Now, if it's clients, you're probably actually going to be on a call with them holding their hand. understand that's sort of like the 30 secondond version of how you would do something
[18:09] like that. So that's where I'm going to leave you when it comes to the Claude OS. As always, if you want my exact setup as well as access to my entire Claude Code master class, you can find
[18:17] that inside of Chase AF Plus. I'll put a link to that in the description. But other than that, I hope this gave you kind of better insight and some guidance
[18:25] when it comes to creating this for yourself. So, let me know what you thought about this in the comments, and I'll see you around.
