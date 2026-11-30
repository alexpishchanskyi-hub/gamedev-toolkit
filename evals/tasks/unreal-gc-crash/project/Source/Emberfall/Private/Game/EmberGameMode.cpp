#include "Game/EmberGameMode.h"
#include "Characters/EmberCharacter.h"
#include "Game/EmberPlayerController.h"
#include "TimerManager.h"

AEmberGameMode::AEmberGameMode()
{
	DefaultPawnClass = AEmberCharacter::StaticClass();
	PlayerControllerClass = AEmberPlayerController::StaticClass();
}

void AEmberGameMode::OnPlayerDied(AController* PlayerController)
{
	if (!PlayerController)
	{
		return;
	}
	FTimerDelegate Respawn = FTimerDelegate::CreateWeakLambda(this, [this, PlayerController]()
	{
		RestartPlayer(PlayerController);
	});
	GetWorldTimerManager().SetTimer(RespawnTimer, Respawn, RespawnDelay, false);
}
