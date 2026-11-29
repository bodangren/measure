---
title: 'The Chibi Quest expansion of Primary Advantage: a page for school leaders'
author: 'Reading Advantage (Thailand)'
date: 'Companion to paper 2, v0.3, 2026-11-29'
---

A class of primary students opens the Primary Advantage app and steps into Chibi Quest, a game world. Every student page sits in this world. The home page shows the class quest, one boss that the whole class fights together. Class goals, such as reading on several days, earn power-ups for the battle. The 3D story games and a cast of characters wait in the same world. New printed workbooks carry a matching look.

![The Chibi Quest world in the public teaser (left) and the class quest in the app (right).](figures/chibi-quest-world.png)

## How often the app changes

Our team built this expansion with an AI agent workflow in October and November 2026. In one agent month, the first month of the expansion work, the app received 586 changes to app code. The twelve months before agent work received 361. The agent month made more changes than the whole year before it. The count shows how much work the team can put into the app in one month. Agents make their changes in smaller steps, so a count of changes does not measure progress.

## How the work is checked

Each group of work has a written plan. The workflow requires a test that fails first, and the code must then make it pass. An AI model from a different maker than the model that wrote the work reviews the result. A gate at the end of each phase decides if the work goes on. A gate is a check that stops the work until a fault is fixed. In the 11 tracks that we read in full, gates refused work 31 times, and the work went back to be fixed.

Here is one case. The team gave new Primary Advantage workbooks the Chibi Quest look by default. Two reviewers found that the same change would also have changed the look of a book of another series that schools already use. The team limited the new look to new Primary Advantage workbooks. The shipped book kept its look, and the gate caught the fault before the change was accepted.

The full paper gives the method and every count.
