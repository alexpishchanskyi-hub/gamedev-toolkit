#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "EmberGameMode.generated.h"

UCLASS()
class EMBERFALL_API AEmberGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AEmberGameMode();

	void OnPlayerDied(AController* PlayerController);

protected:
	UPROPERTY(EditDefaultsOnly, Category = "Rules")
	float RespawnDelay = 3.f;

	UPROPERTY(EditDefaultsOnly, Category = "Rules")
	int32 StartingLives = 3;

private:
	FTimerHandle RespawnTimer;
};
