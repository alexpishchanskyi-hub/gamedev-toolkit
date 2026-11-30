#pragma once

#include "CoreMinimal.h"
#include "Engine/GameInstance.h"
#include "EmberGameInstance.generated.h"

class UEmberSaveGame;

UCLASS()
class EMBERFALL_API UEmberGameInstance : public UGameInstance
{
	GENERATED_BODY()

public:
	virtual void Init() override;

	UFUNCTION(BlueprintCallable, Category = "Save")
	void SaveProgress();

	UFUNCTION(BlueprintCallable, Category = "Save")
	void LoadProgress();

	UEmberSaveGame* GetSave() const { return CurrentSave; }

private:
	UPROPERTY()
	TObjectPtr<UEmberSaveGame> CurrentSave;

	static const FString SlotName;
};
