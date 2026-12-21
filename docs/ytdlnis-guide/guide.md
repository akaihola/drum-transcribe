# Getting a YouTube song into Drumless on an Android phone

**Draft, 2026-12-21.** Steps 1 to 3 and 6 were walked through on an Android 15
emulator in English. Steps 4 and 5 are written from the app's own texts and
are not yet illustrated or tested by the writer. Finnish names of Android's
own buttons are from memory and still need checking on a Finnish phone.

Drumless cannot always fetch a song from YouTube itself. This guide shows
another way. A free app called YTDLnis saves the song's sound on your phone.
You then give that sound file to Drumless.

You do this setup once. After that, each song takes about a minute.

Finnish button names are in brackets, like this: **Install** [Asenna].

## What you need

- An Android phone with the Chrome browser.
- About 300 MB of free space.
- Wi-Fi is best. The app is a 70 MB download.

## 1. Download the app

YTDLnis is not in the Play Store. You download it from its makers' page.

1. On your phone, tap this link:
   [Download YTDLnis 1.9.1.1][apk].
2. Chrome warns that the file might be harmful. Chrome says this about
   every app from outside the Play Store. Tap **Download anyway**
   [Lataa silti].

   <img src="img/01-download-anyway.png" width="270" alt="Chrome asks whether to download the file anyway">

3. Wait until the download is finished. It can take a minute.

If the link says the file does not fit your phone, your phone is unusually
old. Ask the person who gave you this guide for help.

## 2. Install the app

1. In Chrome, tap the three dots in the top right corner. Tap **Downloads**
   [Lataukset].

   <img src="img/02-chrome-menu.png" width="270" alt="Chrome's menu with Downloads">

2. Tap the file whose name starts with **YTDLnis**.

   <img src="img/03-downloads-list.png" width="270" alt="The downloaded YTDLnis file in Chrome's list">

3. The phone says it is not allowed to install unknown apps from Chrome.
   Tap **Settings** [Asetukset].

   <img src="img/04-not-allowed.png" width="270" alt="Notice that Chrome may not install apps yet">

4. Turn on **Allow from this source** [Salli tästä lähteestä].

   <img src="img/05-allow-source.png" width="270" alt="The switch Allow from this source">

5. The phone asks whether you want to install the app. Tap **Install**
   [Asenna].

   <img src="img/06-install-question.png" width="270" alt="The question Do you want to install this app">

   If the question does not appear, go back and tap the file again.

6. Your phone may offer to scan the app first. That is fine: let it scan,
   then continue.
7. When the phone says **App installed**, tap **Open** [Avaa].

   <img src="img/07-installed.png" width="270" alt="App installed, with the Open button">

## 3. Set up the app

The app's welcome screens are in English on every phone.

1. Tap **Get started**.

   <img src="img/08-welcome.png" width="270" alt="The app's welcome screen">

2. On the **Read the guide** screen, tap **Next**.
3. On the **Permissions** screen, tap **Allow** next to **Notifications**.
   Then tap **Allow** [Salli] in the question the phone shows. Leave the
   other two as they are. Tap **Next**.

   <img src="img/09-permissions.png" width="270" alt="Permissions screen with notifications allowed">

4. On the **Updates** screen, change nothing. Both switches should be on.
   Tap **Finish**.

   <img src="img/10-updates.png" width="270" alt="Updates screen with both switches on">

5. You now see the app's main screen. You can close the app.

   <img src="img/11-app-home.png" width="270" alt="The app's main screen">

## 4. Save a song's sound from YouTube

*Not yet illustrated. The share picture below was taken in Chrome, not in
the YouTube app.*

1. Open the song in the YouTube app.
2. Tap **Share** [Jaa] below the video.
3. Find **YTDLnis** in the list of apps and tap it. You may need to scroll,
   or tap **More** [Lisää] first.

   <img src="img/12-share-sheet.png" width="270" alt="The phone's share list with YTDLnis in it">

4. YTDLnis opens a card for the song. Tap **Audio** [Ääni] at the top of
   the card.
5. Tap **Download** [Lataus] at the bottom of the card.
6. Wait for the notification that the download is finished.

The sound file is now on your phone. It is in the folder
**Download / YTDLnis / Audio**.

## 5. If the download fails

*Not yet tested.*

- Try once more. YouTube sometimes refuses the first try.
- Open YTDLnis. If it offers an update, accept it and try again.

## 6. Give the song to Drumless

1. Open [Drumless][drumless] in Chrome.
2. Tap **Pick a song file**.

   <img src="img/13-drumless-home.png" width="270" alt="Drumless front page with Pick a song file">

3. Chrome may ask to take pictures and record video. Tap **Don't allow**
   [Älä salli]. Drumless does not need the camera.
4. A list of files opens. Tap **Audio** [Ääni] at the top to see only
   sound files.
5. Tap the song you just saved. Drumless starts working at once.

   <img src="img/14-pick-file.png" width="270" alt="The phone's file list showing the saved song">

6. Keep the page open. The drumless track is ready in a few minutes.

[apk]: https://github.com/deniscerri/ytdlnis/releases/download/v1.9.1.1/YTDLnis-1.9.1.1-arm64-v8a-release-github.apk
[drumless]: https://plokkaus.vempai.men/
