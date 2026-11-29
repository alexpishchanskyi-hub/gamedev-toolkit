#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "EmberSaveGame.generated.h"

UCLASS()
class EMBERFALL_API UEmberSaveGame : public USaveGame
{
	GENERATED_BODY()

public:
	UPROPERTY(SaveGame)
	int32 Gold = 0;

	UPROPERTY(SaveGame)
	FName LastCheckpoint;

	UPROPERTY(SaveGame)
	TArray<FName> UnlockedWeapons;

	UPROPERTY(SaveGame)
	TMap<FName, int32> ItemCounts;
};
