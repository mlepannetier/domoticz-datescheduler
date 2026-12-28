# DateScheduler - plugin Domoticz

Met en pause un automatisme entre une date de début et une date de fin, comme la suspension d'une alarme dans l'horloge Android. On ne gère que des dates, sans heure.

- La pause commence le jour de début à 00:00.
- La date de fin est incluse : la reprise a lieu le lendemain à 00:00.
- L'état est recalculé toutes les 30 secondes et conservé après un redémarrage (Domoticz.Configuration).

Écrit pour Domoticz 2026.4 (canal WebSocket des plugins).

## Devices créés

| Unit | Nom    | Type          | Rôle                                                       |
|------|--------|---------------|------------------------------------------------------------|
| 1    | Pause  | Interrupteur  | On = pause active, Off = fonctionnement normal             |
| 2    | Statut | Texte         | Ex. "Suspendu du 30/12/2026 au 04/01/2027 (reprise le 05/01/2027)" |

États affichés dans la page : Aucune pause, En attente, Suspendu, Terminé.

Action manuelle sur l'interrupteur Pause :
- Off pendant une pause active : "Reprendre maintenant" (la programmation est effacée). Une pause future n'est pas touchée.
- On : la pause démarre aujourd'hui et se termine à la date de fin prévue, ou aujourd'hui s'il n'y en a pas.

## Installation (Docker)

1. Copier le dossier dans les plugins :

       cp -r DateScheduler /opt/docker_domoticz/userdata/plugins/

2. Redémarrer Domoticz :

       docker restart domoticz

3. Réglages > Matériel : ajouter un matériel de type "Date Scheduler (pause par dates)" avec un nom explicite, par ex. "Pause chauffage".
4. La page s'installe automatiquement dans www/templates et apparaît dans le menu Custom > DateScheduler. Si le menu Custom n'apparaît pas, recharger la page du navigateur (Ctrl+F5).

Une instance correspond à un équipement à mettre en pause. Pour en gérer plusieurs, ajouter plusieurs matériels : la page affiche une carte par instance.

Note Docker : www/templates n'est pas persistant dans le conteneur, mais le plugin recopie la page à chaque démarrage.

## Utilisation dans les scripts

Le nom exact du device est visible dans Réglages > Dispositifs (il peut être préfixé par le nom du matériel).

Lua :

    commandArray = {}
    if otherdevices['Pause'] == 'On' then
        return commandArray   -- automatisme suspendu
    end
    -- ... automatisme normal ...
    return commandArray

dzVents :

    if domoticz.devices('Pause').state == 'On' then return end

Blockly : condition "Pause = Off" avant l'action.

## Dépannage

- Activer Debug = True dans le matériel, puis consulter Réglages > Log.
- "Dossier www de Domoticz introuvable" : la page n'a pas pu être copiée. La copier à la main dans /opt/domoticz/www/templates/ dans le conteneur.
- La page affiche "Aucune instance ne répond" : vérifier que le matériel est activé, et que l'utilisateur connecté a au moins les droits "Switcher" (obligatoires pour envoyer des commandes au plugin).
