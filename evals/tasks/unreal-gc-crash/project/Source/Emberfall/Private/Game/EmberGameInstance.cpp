#include "Game/EmberGameInstance.h"
#include "Game/EmberSaveGame.h"
#include "Kismet/GameplayStatics.h"

const FString UEmberGameInstance::SlotName = TEXT("Slot0");

void UEmberGameInstance::Init()
{
	Super::Init();
	LoadProgress();
}

void UEmberGameInstance::SaveProgress()
{
	if (CurrentSave)
	{
		UGameplayStatics::SaveGameToSlot(CurrentSave, SlotName, 0);
	}
}

void UEmberGameInstance::LoadProgress()
{
	CurrentSave = Cast<UEmberSaveGame>(UGameplayStatics::LoadGameFromSlot(SlotName, 0));
	if (!CurrentSave)
	{
		CurrentSave = Cast<UEmberSaveGame>(UGameplayStatics::CreateSaveGameObject(UEmberSaveGame::StaticClass()));
	}
}
